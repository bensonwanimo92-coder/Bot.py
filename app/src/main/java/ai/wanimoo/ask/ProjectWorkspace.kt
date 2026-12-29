package ai.wanimoo.ask

import android.content.Context
import android.net.Uri
import androidx.documentfile.provider.DocumentFile

internal class ProjectWorkspace(private val context: Context, private val treeUri: Uri) {
    private val root get() = DocumentFile.fromTreeUri(context, treeUri)
        ?: error("Selected project folder is unavailable")

    fun inventory(): String {
        val out = StringBuilder()
        var count = 0
        fun walk(folder: DocumentFile, prefix: String, depth: Int) {
            if (depth > 3 || count >= 80) return
            folder.listFiles().sortedBy { it.name ?: "" }.forEach { file ->
                if (count >= 80) return
                val name = file.name ?: return@forEach
                if (name.startsWith(".") || name in setOf("build", ".git", "node_modules")) return@forEach
                val path = if (prefix.isEmpty()) name else "$prefix/$name"
                if (file.isDirectory) walk(file, path, depth + 1)
                else if (file.length() in 0..262144 && allowed(path)) {
                    count++
                    out.append(path).append(" (").append(file.length()).append(" bytes)\n")
                }
            }
        }
        walk(root, "", 0)
        return out.toString().take(12000)
    }

    fun read(path: String): String {
        val file = resolve(path) ?: error("File not found inside the selected project")
        require(file.isFile && file.length() <= 65536) { "File is too large to read safely" }
        return context.contentResolver.openInputStream(file.uri)?.bufferedReader()?.use { it.readText() }
            ?: error("Cannot read selected file")
    }

    fun write(path: String, content: String) {
        require(content.toByteArray().size <= 65536) { "Proposed file exceeds 64 KB" }
        require(allowed(path) && path.split('/').none { it.isBlank() || it == "." || it == ".." }) { "Unsafe project path" }
        val parts = path.split('/')
        var folder = root
        parts.dropLast(1).forEach { segment ->
            folder = folder.findFile(segment) ?: folder.createDirectory(segment)
                ?: error("Cannot create project directory")
            require(folder.isDirectory) { "Invalid directory path" }
        }
        val name = parts.last()
        val existing = folder.findFile(name)
        val target = existing ?: folder.createFile("text/plain", name) ?: error("Cannot create file")
        require(target.isFile) { "Target is not a file" }
        context.contentResolver.openOutputStream(target.uri, "wt")?.bufferedWriter()?.use { it.write(content) }
            ?: error("Cannot write approved file")
    }

    private fun resolve(path: String): DocumentFile? {
        if (!allowed(path) || path.split('/').any { it.isBlank() || it == "." || it == ".." }) return null
        var current = root
        path.split('/').forEachIndexed { index, part ->
            current = current.findFile(part) ?: return null
            if (index < path.split('/').lastIndex && !current.isDirectory) return null
        }
        return current
    }

    private fun allowed(path: String): Boolean {
        val ext = path.substringAfterLast('.', "").lowercase()
        return ext in setOf("kt","java","py","js","ts","tsx","jsx","json","xml","md","txt","gradle","kts","yml","yaml","html","css","sql","sh","toml","properties")
    }
}
