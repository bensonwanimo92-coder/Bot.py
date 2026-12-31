"""Resumable LoRA training for Wanimo's original from-scratch Transformer."""
from __future__ import annotations
import argparse, hashlib, json, random
from pathlib import Path
import torch
from model.config import ModelConfig, TrainConfig
from model.tokenizer import ByteTokenizer
from model.transformer import WanimooTransformer
from model.train import make_splits, get_batch, estimate_loss
from model.lora import inject_lora, adapter_state_dict, merge_lora

def sha256(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def atomic_save(obj,path):
    path=Path(path); tmp=path.with_suffix(path.suffix+".tmp")
    torch.save(obj,tmp); tmp.replace(path)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--resume",required=True,help="original Wanimo base checkpoint")
    p.add_argument("--resume-training",default="",help="optional LoRA training_state.pt to resume exactly")
    p.add_argument("--data",required=True); p.add_argument("--validation-data",required=True)
    p.add_argument("--additional-steps",type=int,default=6000); p.add_argument("--output",default="wanimo-lora")
    p.add_argument("--rank",type=int,default=8); p.add_argument("--alpha",type=float,default=16.)
    p.add_argument("--dropout",type=float,default=.05); p.add_argument("--learning-rate",type=float,default=1e-4)
    p.add_argument("--batch-size",type=int,default=8); p.add_argument("--device",choices=("auto","cpu","cuda"),default="auto")
    p.add_argument("--eval-interval",type=int,default=100); p.add_argument("--checkpoint-interval",type=int,default=250)
    a=p.parse_args()
    if min(a.additional_steps,a.batch_size,a.eval_interval,a.checkpoint_interval)<1: p.error("steps, batch size and intervals must be positive")
    device=("cuda" if torch.cuda.is_available() else "cpu") if a.device=="auto" else a.device
    if device=="cuda" and not torch.cuda.is_available(): p.error("CUDA requested but unavailable")
    base,data,val=map(lambda x:Path(x).resolve(),(a.resume,a.data,a.validation_data))
    if not all(x.is_file() for x in (base,data,val)): raise FileNotFoundError("Base checkpoint or data file missing")
    if data==val: raise ValueError("Training and validation files must be different")
    base_hash, data_hash, val_hash=sha256(base),sha256(data),sha256(val)
    saved=torch.load(base,map_location="cpu",weights_only=False)
    cfg=ModelConfig(**saved["model_config"])
    model=WanimooTransformer(cfg)
    model.load_state_dict(saved["model_state"],strict=True)
    trainable=inject_lora(model,a.rank,a.alpha,a.dropout)
    model.to(device)
    optimizer=torch.optim.AdamW([x for x in model.parameters() if x.requires_grad],lr=a.learning_rate,weight_decay=.01)
    start=int(saved.get("step",0))
    if a.resume_training:
        state=torch.load(a.resume_training,map_location="cpu",weights_only=False)
        expected={"base":base_hash,"train":data_hash,"validation":val_hash,"rank":a.rank,"alpha":a.alpha}
        if state.get("identity")!=expected: raise ValueError("Resume state does not match base checkpoint, datasets or LoRA settings")
        model.load_state_dict(state["model"],strict=True); optimizer.load_state_dict(state["optimizer"])
        start=int(state["step"])
        if state.get("torch_rng") is not None: torch.set_rng_state(state["torch_rng"].cpu())
        if device=="cuda" and state.get("cuda_rng") is not None: torch.cuda.set_rng_state_all(state["cuda_rng"])
        if state.get("python_rng") is not None: random.setstate(state["python_rng"])
    tokenizer=ByteTokenizer()
    train_data,val_data=make_splits(tokenizer,cfg.block_size,str(data),str(val))
    out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    identity={"base":base_hash,"train":data_hash,"validation":val_hash,"rank":a.rank,"alpha":a.alpha}
    target=start+a.additional_steps
    for step in range(start+1,target+1):
        model.train(); x,y=get_batch(train_data,a.batch_size,cfg.block_size,device)
        _,loss=model(x,y); optimizer.zero_grad(set_to_none=True); loss.backward()
        torch.nn.utils.clip_grad_norm_([x for x in model.parameters() if x.requires_grad],1.0); optimizer.step()
        if step%a.eval_interval==0 or step==target:
            metrics=estimate_loss(model,train_data,val_data,TrainConfig(max_steps=target,batch_size=a.batch_size),device)
            print(f"step {step}/{target} train_loss={metrics['train']:.5f} val_loss={metrics['val']:.5f}",flush=True)
        if step%a.checkpoint_interval==0 or step==target:
            training_state={"step":step,"model":model.state_dict(),"optimizer":optimizer.state_dict(),"identity":identity,
                "torch_rng":torch.get_rng_state(),"cuda_rng":torch.cuda.get_rng_state_all() if device=="cuda" else None,
                "python_rng":random.getstate(),"model_config":cfg.to_dict()}
            atomic_save(training_state,out/"training_state.pt")
            atomic_save(adapter_state_dict(model),out/"adapter_model.pt")
            merged_model= WanimooTransformer(cfg).to(device)
            merged_model.load_state_dict(saved["model_state"],strict=True)
            # Apply the trained adapter to a separate copy; the training model and optimizer remain untouched.
            inject_lora(merged_model,a.rank,a.alpha,0.0)
            merged_model.load_state_dict(model.state_dict(),strict=True)
            merge_lora(merged_model)
            atomic_save({"model_config":cfg.to_dict(),"model_state":merged_model.state_dict(),"step":step,
                "base_checkpoint_sha256":base_hash,"corpus_sha256":data_hash,"validation_sha256":val_hash,
                "adapter_config":{"method":"LoRA","rank":a.rank,"alpha":a.alpha,"dropout":a.dropout,
                "targets":["qkv","proj","mlp.0","mlp.2"],"trainable_parameters":trainable,
                "base_model":"Wanimo original from-scratch Transformer"}},out/"merged_model.pt")
            print(f"Resumable state + merged model saved at step {step}",flush=True)
    manifest={"step":target,"additional_steps":a.additional_steps,"method":"LoRA","rank":a.rank,"alpha":a.alpha,
        "trainable_parameters":trainable,"base_checkpoint_sha256":base_hash,"training_data_sha256":data_hash,
        "validation_data_sha256":val_hash,"warning":"Token loss is not proof of working code; run isolated program tests."}
    (out/"adapter_config.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__": main()
