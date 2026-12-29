package ai.wanimoo.ask

import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

internal data class MediaAttachment(
    val uri: Uri,
    val name: String,
    val mime: String,
    val size: Long,
    val text: String?
) {
    fun promptDescription(): String {
        val detail = if (size >= 0) " (" + (size / 1024) + " KB)" else ""
        return name + " [" + mime + "]" + detail + (text?.let { "\nExtracted text:\n" + it.take(24000) } ?: "")
    }
}

@Composable
internal fun AttachmentPicker(onChanged: (List<MediaAttachment>) -> Unit) {
    val context = LocalContext.current
    var selected by remember { mutableStateOf(emptyList<MediaAttachment>()) }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        val added = uris.mapNotNull { uri ->
            runCatching {
                context.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
                var name = "attachment"
                var size = -1L
                context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)?.use { cursor ->
                    if (cursor.moveToFirst()) {
                        val ni = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                        val si = cursor.getColumnIndex(OpenableColumns.SIZE)
                        if (ni >= 0) name = cursor.getString(ni) ?: name
                        if (si >= 0 && !cursor.isNull(si)) size = cursor.getLong(si)
                    }
                }
                val mime = context.contentResolver.getType(uri) ?: "application/octet-stream"
                val isText = mime.startsWith("text/") || mime in setOf("application/json", "application/xml", "application/javascript") ||
                    listOf(".md", ".kt", ".py", ".java", ".js", ".txt", ".gradle", ".xml").any { name.endsWith(it, true) }
                val text = if (isText) context.contentResolver.openInputStream(uri)?.bufferedReader()?.use { it.readText().take(24000) } else null
                MediaAttachment(uri, name, mime, size, text)
            }.getOrNull()
        }
        selected = (selected + added).distinctBy { it.uri }.take(8)
        onChanged(selected)
    }
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        TextButton(onClick = { launcher.launch(arrayOf("*/*")) }) {
            Text("＋ Attach photo, video, document or code")
        }
        selected.forEach { item ->
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(item.name + " · " + item.mime, color = Color.LightGray, fontSize = 11.sp, modifier = Modifier.weight(1f))
                TextButton(onClick = {
                    selected = selected.filterNot { it.uri == item.uri }
                    onChanged(selected)
                }) { Text("Remove") }
            }
        }
        Text("Up to 8 files. Text/code is included; photos and sampled video frames are scanned for readable text on this device.", color = Color.LightGray, fontSize = 10.sp)
    }
}
