# Keep ONNX Runtime JNI bindings available after R8 shrinking.
-keep class ai.onnxruntime.** { *; }
-dontwarn ai.onnxruntime.**
