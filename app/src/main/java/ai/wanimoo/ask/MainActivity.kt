package ai.wanimoo.ask

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import ai.onnxruntime.*
import java.nio.LongBuffer
import java.nio.FloatBuffer
import kotlin.math.exp

private val Navy = Color(0xFF0A1A2F)
private val Cyan = Color(0xFF4DD0E1)
private data class Message(val user: Boolean, val text: String)

class MainActivity : ComponentActivity() {
    private var env: OrtEnvironment? = null
    private var session: OrtSession? = null
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        try {
            val model = assets.open("ask_wanimoo.onnx")
            val bytes = model.readBytes(); model.close()
            env = OrtEnvironment.getEnvironment()
            session = env!!.createSession(bytes)
        } catch (_: Exception) { session = null }
        setContent { ChatScreen() }
    }
    override fun onDestroy() { session?.close(); env?.close(); super.onDestroy() }

    @Composable private fun ChatScreen() {
        var prompt by remember { mutableStateOf("") }
        var busy by remember { mutableStateOf(false) }
        var messages by remember { mutableStateOf(listOf(Message(false, "Ask Wanimoo AI — coding assistant. This build runs the bundled model locally when the model asset is available."))) }
        val scope = rememberCoroutineScope()
        MaterialTheme(colorScheme = darkColorScheme(primary = Cyan, background = Navy, surface = Color(0xFF10243B))) {
            Column(Modifier.fillMaxSize().background(Navy).padding(16.dp)) {
                Text("ASK WANIMOO", color = Cyan, fontSize = 23.sp)
                Text(if (session == null) "Model unavailable — this APK needs a successfully exported ONNX model." else "ON-DEVICE MODEL", color = Color.LightGray, fontSize = 12.sp)
                Spacer(Modifier.height(12.dp))
                LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    items(messages) { m ->
                        Surface(color = if (m.user) Color(0xFF16445A) else Color(0xFF172D46), shape = RoundedCornerShape(14.dp)) {
                            Text(m.text, Modifier.padding(12.dp), color = Color.White)
                        }
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(prompt, { prompt = it }, Modifier.weight(1f), placeholder = { Text("Ask a coding question…") }, enabled = !busy)
                    Button(enabled = prompt.isNotBlank() && !busy, onClick = {
                        val q = prompt.trim(); prompt = ""; messages = messages + Message(true, q); busy = true
                        scope.launch {
                            val answer = withContext(Dispatchers.Default) { infer(q) }
                            messages = messages + Message(false, answer); busy = false
                        }
                    }) { Text(if (busy) "…" else "Send") }
                }
            }
        }
    }

    private fun infer(prompt: String): String {
        val s = session ?: return "The model file is not bundled yet. The APK build must pass the checkpoint-to-ONNX export and inference checks first."
        return try {
            val ids = (listOf(256) + prompt.toByteArray(Charsets.UTF_8).map { it.toInt() and 255 }).takeLast(128).toMutableList()
            repeat(80) {
                val input = OnnxTensor.createTensor(env, LongBuffer.wrap(ids.map { it.toLong() }.toLongArray()), longArrayOf(1, ids.size.toLong()))
                val out = s.run(mapOf("input_ids" to input))
                val tensor = out[0] as OnnxTensor
                val values = (tensor.value as Array<*>)[0] as Array<FloatArray>
                val logits = values.last()
                val next = logits.indices.maxByOrNull { logits[it] } ?: 257
                input.close(); out.close()
                if (next == 257) return@repeat
                ids.add(next); if (ids.size > 128) ids.removeAt(0)
            }
            ids.filter { it in 0..255 }.toIntArray().let { String(it.map { b -> b.toByte() }.toByteArray(), Charsets.UTF_8) }.ifBlank { "The model returned no text. Its coding capability is still experimental." }
        } catch (e: Exception) { "Local inference failed: ${e.message ?: "unknown error"}" }
    }
}
