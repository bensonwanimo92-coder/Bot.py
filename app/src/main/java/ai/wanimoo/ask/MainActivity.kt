package ai.wanimoo.ask

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.lifecycleScope
import ai.onnxruntime.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.nio.LongBuffer
import java.security.MessageDigest
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import org.json.JSONObject
import org.json.JSONArray
import kotlin.math.max

private val Navy = Color(0xFF0A1A2F)
private val Cyan = Color(0xFF4DD0E1)
private data class Message(val user: Boolean, val text: String)

class MainActivity : ComponentActivity() {
    @Volatile private var env: OrtEnvironment? = null
    @Volatile private var session: OrtSession? = null
    private val modelFile by lazy { File(filesDir, "ask_wanimoo.onnx") }
    @Volatile private var modelFailure: String? = null
    private val modelReleaseTag = "ask-wanimoo-step-500-4f4b3a49"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        env = OrtEnvironment.getEnvironment()
        manifestStep = getSharedPreferences("ask_wanimoo_model", MODE_PRIVATE).getInt("step", 0)
        if (modelFile.isFile) {
            try { session = env!!.createSession(modelFile.absolutePath); modelFailure = null } catch (e: Exception) { session = null; modelFailure = "Saved model could not be opened: ${e.message ?: e.javaClass.simpleName}" }
        }
        setContent { ChatScreen() }
    }

    override fun onStart() {
        super.onStart()
        lifecycleScope.launch {
            val status = withContext(Dispatchers.IO) { refreshModel() }
            modelStatus = status
        }
    }

    private var modelStatus by mutableStateOf("Checking GitHub for the latest trained model…")

    private fun refreshModel(): String {
        return try {
            val release = getJson("https://api.github.com/repos/bensonwanimo92-coder/Bot.py/releases/tags/$modelReleaseTag")
            val assets = release.getJSONArray("assets")
            var modelUrl: String? = null
            var manifestUrl: String? = null
            for (i in 0 until assets.length()) {
                val asset = assets.getJSONObject(i)
                when (asset.optString("name")) {
                    "ask_wanimoo.onnx" -> modelUrl = asset.optString("browser_download_url")
                    "model_manifest.json" -> manifestUrl = asset.optString("browser_download_url")
                }
            }
            if (modelUrl == null || manifestUrl == null) {
                return if (session == null) "No compatible model has been published yet." else "Using saved model; latest release has no Android model yet."
            }
            val manifest = getJson(manifestUrl)
            val expected = manifest.optString("onnx_sha256")
            val step = manifest.optInt("step", 0)
            if (expected.length != 64) { modelFailure = "Published model manifest has an invalid checksum."; return "Model update rejected: invalid checksum manifest." }
            val currentStep = manifestStep
            if (modelFile.isFile && step <= currentStep && session != null) return "Model ready · training step $currentStep"
            val temp = File(cacheDir, "ask_wanimoo_download.tmp")
            download(modelUrl, temp)
            val actual = sha256(temp)
            if (!actual.equals(expected, ignoreCase = true)) {
                temp.delete()
                return "Model update rejected: checksum did not match."
            }
            val newSession = env!!.createSession(temp.absolutePath)
            val target = File(filesDir, "ask_wanimoo.onnx")
            if (target.exists()) target.delete()
            if (!temp.renameTo(target)) {
                temp.copyTo(target, overwrite = true); temp.delete()
            }
            val previous = session
            session = newSession
            previous?.close()
            manifestStep = step
            getSharedPreferences("ask_wanimoo_model", MODE_PRIVATE).edit().putInt("step", step).apply()
            "Connected to GitHub · model step $step · running on this device".also { modelFailure = null }
        } catch (e: Exception) {
            ("Model connection failed: ${e.message ?: e.javaClass.simpleName}").also { modelFailure = it }
        }
    }

    @Volatile private var manifestStep: Int = 0

    private fun getJson(url: String): JSONObject {
        val connection = URL(url).openConnection() as HttpURLConnection
        connection.connectTimeout = 15000
        connection.readTimeout = 30000
        connection.setRequestProperty("Accept", "application/vnd.github+json")
        connection.setRequestProperty("User-Agent", "Ask-Wanimoo-Android")
        return try { JSONObject(connection.inputStream.bufferedReader().use { it.readText() }) }
        finally { connection.disconnect() }
    }

    private fun download(url: String, destination: File) {
        val connection = URL(url).openConnection() as HttpURLConnection
        connection.connectTimeout = 15000
        connection.readTimeout = 120000
        connection.setRequestProperty("User-Agent", "Ask-Wanimoo-Android")
        try { connection.inputStream.use { input -> destination.outputStream().use { output -> input.copyTo(output) } } }
        finally { connection.disconnect() }
    }

    private fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buffer = ByteArray(8192)
            while (true) { val count = input.read(buffer); if (count < 0) break; digest.update(buffer, 0, count) }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    private fun loadHistory(): List<Message> {
        return runCatching {
            val raw = getSharedPreferences("ask_wanimoo_chat", MODE_PRIVATE).getString("history", "[]") ?: "[]"
            val array = JSONArray(raw)
            (0 until array.length()).map { index ->
                val item = array.getJSONObject(index)
                Message(item.optBoolean("user"), item.optString("text"))
            }.takeLast(100)
        }.getOrDefault(emptyList())
    }

    private fun saveHistory(messages: List<Message>) {
        val array = JSONArray()
        messages.takeLast(100).forEach { message ->
            array.put(JSONObject().put("user", message.user).put("text", message.text))
        }
        getSharedPreferences("ask_wanimoo_chat", MODE_PRIVATE).edit()
            .putString("history", array.toString()).apply()
    }

    private fun saveFeedback(question: String, answer: String, helpful: Boolean) {
        // Feedback stays local until an approved export/training pipeline exists.
        val record = JSONObject()
            .put("timestamp_ms", System.currentTimeMillis())
            .put("question", question)
            .put("answer", answer)
            .put("helpful", helpful)
        File(filesDir, "feedback.jsonl").appendText(record.toString() + "\n")
        LearningMemory(this).rate(question, helpful)
    }

    @Composable private fun ChatScreen() {
        var prompt by remember { mutableStateOf("") }
        var busy by remember { mutableStateOf(false) }
        var showConnectionSettings by remember { mutableStateOf(false) }
        var remoteConfig by remember { mutableStateOf(RemoteInference.load(this@MainActivity)) }
        var endpointDraft by remember { mutableStateOf(remoteConfig?.endpoint ?: "https://wanimo-core-engine.bensonwanimo92.workers.dev") }
        var tokenDraft by remember { mutableStateOf(remoteConfig?.token.orEmpty()) }
        var creativeMode by remember { mutableStateOf("Ask") }
        var attachments by remember { mutableStateOf(emptyList<MediaAttachment>()) }
        var projectUri by remember { mutableStateOf(getSharedPreferences("ask_wanimoo_workspace", MODE_PRIVATE).getString("tree_uri", null)?.let(Uri::parse)) }
        var workspaceInfo by remember { mutableStateOf(if (projectUri == null) "No project connected" else "Project folder connected") }
        var pendingWrite by remember { mutableStateOf<Pair<String, String>?>(null) }
        val folderPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
            if (uri != null) {
                runCatching { contentResolver.takePersistableUriPermission(uri, android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION or android.content.Intent.FLAG_GRANT_WRITE_URI_PERMISSION) }
                projectUri = uri
                getSharedPreferences("ask_wanimoo_workspace", MODE_PRIVATE).edit().putString("tree_uri", uri.toString()).apply()
                workspaceInfo = "Project connected · " + runCatching { ProjectWorkspace(this@MainActivity, uri).inventory().lineSequence().count() }.getOrDefault(0) + " files indexed"
            }
        }
        var messages by remember { mutableStateOf(loadHistory().ifEmpty { listOf(Message(false, "Ask Wanimo AI — coding assistant. Model updates are checked from GitHub and inference runs on this device.")) }) }
        LaunchedEffect(messages) { saveHistory(messages) }
        val scope = rememberCoroutineScope()
        MaterialTheme(colorScheme = darkColorScheme(primary = Cyan, background = Navy, surface = Color(0xFF10243B))) {
            Column(Modifier.fillMaxSize().background(Navy).padding(16.dp)) {
                Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    Text("ASK WANIMO", color = Cyan, fontSize = 23.sp, modifier = Modifier.weight(1f))
                    TextButton(onClick = {
                        endpointDraft = remoteConfig?.endpoint ?: "https://wanimo-core-engine.bensonwanimo92.workers.dev"
                        tokenDraft = remoteConfig?.token.orEmpty()
                        showConnectionSettings = true
                    }) { Text("Online setup") }
                }
                Text(if (remoteConfig == null) "Inference: local model" else "Inference: online API · token encrypted on device", color = Color.LightGray, fontSize = 11.sp)
                if (showConnectionSettings) {
                    AlertDialog(
                        onDismissRequest = { showConnectionSettings = false },
                        title = { Text("Wanimo online connection") },
                        text = {
                            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedTextField(endpointDraft, { endpointDraft = it }, label = { Text("Worker/API base URL") }, placeholder = { Text("https://wanimo-core-engine.bensonwanimo92.workers.dev") }, singleLine = true)
                                OutlinedTextField(tokenDraft, { tokenDraft = it }, label = { Text("Private test API key (not for public release)") }, singleLine = true)
                                Text("This Worker currently accepts one shared API key. Use only for private testing; never ship that key inside a public APK.", fontSize = 11.sp, color = Color.LightGray)
                            }
                        },
                        confirmButton = {
                            TextButton(onClick = {
                                runCatching { RemoteInference.save(this@MainActivity, endpointDraft, tokenDraft) }
                                    .onSuccess {
                                        remoteConfig = RemoteInference.load(this@MainActivity)
                                        modelStatus = "Online API settings saved securely on this device."
                                        showConnectionSettings = false
                                    }
                                    .onFailure { modelStatus = "Connection settings not saved: " + (it.message ?: "invalid settings") }
                            }) { Text("Save") }
                        },
                        dismissButton = {
                            Row {
                                TextButton(onClick = {
                                    RemoteInference.clear(this@MainActivity)
                                    remoteConfig = null
                                    tokenDraft = ""
                                    showConnectionSettings = false
                                    modelStatus = "Online connection removed. Local inference selected."
                                }) { Text("Use local") }
                                TextButton(onClick = { showConnectionSettings = false }) { Text("Cancel") }
                            }
                        }
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf("Ask", "Plan", "Image brief").forEach { mode -> FilterChip(selected = creativeMode == mode, onClick = { creativeMode = mode }, label = { Text(mode) }) }
                }
                Text(modelStatus, color = Color.LightGray, fontSize = 12.sp)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { folderPicker.launch(null) }) { Text(if (projectUri == null) "Connect project" else "Change project") }
                    Text(workspaceInfo, color = Color.LightGray, fontSize = 11.sp, modifier = Modifier.weight(1f))
                }
                pendingWrite?.let { proposal ->
                    Surface(color = Color(0xFF26364A), shape = RoundedCornerShape(10.dp)) {
                        Column(Modifier.fillMaxWidth().padding(10.dp)) {
                            Text("FILE CHANGE PROPOSAL · " + proposal.first, color = Cyan)
                            Text(proposal.second.take(1800), color = Color.White, fontSize = 11.sp)
                            Row {
                                Button(onClick = {
                                    val target = projectUri
                                    val result = if (target == null) "Project folder disconnected." else runCatching {
                                        ProjectWorkspace(this@MainActivity, target).write(proposal.first, proposal.second)
                                        "Approved change written to " + proposal.first + ". No tests have been run."
                                    }.getOrElse { "Write failed: " + it.message }
                                    messages = messages + Message(false, result)
                                    pendingWrite = null
                                }) { Text("Approve & write") }
                                TextButton(onClick = { pendingWrite = null }) { Text("Reject") }
                            }
                        }
                    }
                }
                Spacer(Modifier.height(12.dp))
                LazyColumn(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    itemsIndexed(messages) { index, m ->
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Surface(color = if (m.user) Color(0xFF16445A) else Color(0xFF172D46), shape = RoundedCornerShape(14.dp)) {
                                Text(m.text, Modifier.padding(12.dp), color = Color.White)
                            }
                            if (!m.user) {
                                val previousQuestion = messages.take(index).lastOrNull { it.user }?.text.orEmpty()
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    TextButton(onClick = { saveFeedback(previousQuestion, m.text, true) }) { Text("Helpful") }
                                    TextButton(onClick = { saveFeedback(previousQuestion, m.text, false) }) { Text("Not helpful") }
                                }
                            }
                        }
                    }
                }
                AttachmentPicker { attachments = it }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(prompt, { prompt = it }, Modifier.weight(1f), placeholder = { Text("Ask a coding question…") }, enabled = !busy)
                    Button(enabled = prompt.isNotBlank() && !busy, onClick = {
                        val typed = prompt.trim()
                        prompt = ""
                        val selectedAttachments = attachments
                        attachments = emptyList()
                        if (typed.startsWith("/write ") && typed.contains("\n")) {
                            val pathAndBody = typed.removePrefix("/write ")
                            val relativePath = pathAndBody.substringBefore("\n").trim()
                            val body = pathAndBody.substringAfter("\n")
                            pendingWrite = relativePath to body
                            messages = messages + Message(true, typed) + Message(false, "Review the proposed content and approve before it is written.")
                        } else if (typed.startsWith("/inspect ") || typed.startsWith("/improve ")) {
                            val improve = typed.startsWith("/improve ")
                            val relativePath = typed.substringAfter(" ").trim()
                            messages = messages + Message(true, typed)
                            busy = true
                            scope.launch {
                                val source = withContext(Dispatchers.IO) {
                                    runCatching {
                                        val uri = projectUri ?: error("Connect a project folder first.")
                                        ProjectWorkspace(this@MainActivity, uri).read(relativePath)
                                    }.fold({ it }, { "WORKSPACE_ERROR: " + it.message })
                                }
                                val answer = if (source.startsWith("WORKSPACE_ERROR:")) source.removePrefix("WORKSPACE_ERROR:") else withContext(Dispatchers.Default) {
                                    infer((if (improve) "Review this source file for correctness, security, maintainability and environment compatibility. Return a minimal unified diff only; do not claim to edit it. File: " else "Explain this source file, its role, dependencies and risks. File: ") + relativePath + "\n\nSOURCE:\n" + source)
                                }
                                messages = messages + Message(false, answer)
                                busy = false
                            }
                        } else {
                            val q = (if (creativeMode == "Plan") "Create a structured plan with objectives, requirements, steps, risks and validation: " else if (creativeMode == "Image brief") "Write a detailed image-generation brief with subject, composition, style, lighting, palette and aspect ratio. Do not claim an image was rendered: " else "") + typed + selectedAttachments.joinToString(separator = "", prefix = if (selectedAttachments.isEmpty()) "" else "\n\nAttached files:\n") { it.promptDescription() }
                            messages = messages + Message(true, q)
                            busy = true
                            scope.launch {
                                val workspaceContext = withContext(Dispatchers.IO) {
                                    projectUri?.let { runCatching { "Connected project files (paths only):\n" + ProjectWorkspace(this@MainActivity, it).inventory() }.getOrDefault("") }.orEmpty()
                                }
                                val visualContext = withContext(Dispatchers.IO) { extractMediaContext(this@MainActivity, selectedAttachments) }
                                val enriched = q + if (workspaceContext.isBlank()) "" else "\n\n" + workspaceContext
                                val finalPrompt = enriched +
                                    if (visualContext.isBlank()) "" else "\n\nExtracted photo/video text (OCR):\n" + visualContext
                                val recalled = withContext(Dispatchers.IO) { LearningMemory(this@MainActivity).recall(q) }
                                val learningPrompt = finalPrompt +
                                    if (recalled.isBlank()) "" else "\n\nLOCAL EXPERIENCE MEMORY (examples, not guaranteed facts):\n" + recalled
                                val answer = withContext(Dispatchers.Default) { infer(learningPrompt) }
                                withContext(Dispatchers.IO) { LearningMemory(this@MainActivity).record(q, answer) }
                                messages = messages + Message(false, answer)
                                busy = false
                            }
                        }
                    }) { Text(if (busy) "…" else "Send") }
                }
            }
        }
    }

    private fun infer(prompt: String): String {
        val planned = AdaptiveWorkEngine.prompt(prompt, "")
        val remote = RemoteInference.ask(this, planned)
        return remote ?: TaskCycle.respond(planned) { plannedPrompt -> runModel(plannedPrompt) }
    }

    private fun runModel(prompt: String): String {
        val active = session ?: return modelFailure ?: "Model is not loaded. Open the app while connected to the internet so it can download the published checkpoint."
        val activeEnv = env ?: return "The local inference runtime is unavailable."
        return try {
            val generated = mutableListOf<Int>()
            var ids = (listOf(256) + prompt.toByteArray(Charsets.UTF_8).map { it.toInt() and 255 }).takeLast(128)
            for (iteration in 0 until 120) {
                val input = OnnxTensor.createTensor(activeEnv, LongBuffer.wrap(ids.map { it.toLong() }.toLongArray()), longArrayOf(1, ids.size.toLong()))
                val result = active.run(mapOf("input_ids" to input))
                val logits = result[0].value.let { batch -> ((batch as Array<*>)[0] as Array<FloatArray>).last() }
                val next = logits.indices.maxByOrNull { logits[it] } ?: 257
                input.close()
                result.close()
                if (next == 257) break
                if (next in 0..255) generated.add(next)
                ids = (ids + next).takeLast(128)
            }
            val answer = String(generated.map { it.toByte() }.toByteArray(), Charsets.UTF_8).trim()
            val printable = answer.count { it == '\n' || it == '\t' || it.code >= 32 }.toDouble() / max(1, answer.length)
            val repeated = Regex("(.)\\\\1{5,}").containsMatchIn(answer)
            if (answer.length < 3 || printable < 0.85 || repeated) {
                "I could not produce a reliable answer to that question. This checkpoint is still experimental. Please include the programming language and any relevant code or error so I can narrow it down."
            } else answer
        } catch (e: Exception) { "Inference failed: ${e.message ?: "unknown error"}" }
    }

    override fun onDestroy() {
        session?.close()
        super.onDestroy()
    }
}
