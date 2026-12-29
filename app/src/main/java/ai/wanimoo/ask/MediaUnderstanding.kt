package ai.wanimoo.ask

import android.content.Context
import android.graphics.Bitmap
import android.media.MediaMetadataRetriever
import android.graphics.pdf.PdfRenderer
import java.util.zip.ZipInputStream
import org.xmlpull.v1.XmlPullParser
import android.net.Uri
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume

/**
 * Extracts readable content from user-selected images and sampled video frames.
 * This is OCR-based understanding, not general visual scene recognition.
 */
internal suspend fun extractMediaContext(context: Context, attachments: List<MediaAttachment>): String {
    val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
    val output = StringBuilder()
    try {
        attachments.forEach { item ->
            when {
                item.mime.startsWith("image/") -> {
                    val text = runCatching {
                        val image = InputImage.fromFilePath(context, item.uri)
                        recognize(recognizer, image)
                    }.getOrNull().orEmpty()
                    output.append("\n[PHOTO: ").append(item.name).append("]\n")
                    output.append(if (text.isBlank()) "No readable text detected. The app currently extracts text from photos; visual scene interpretation is not enabled yet." else text.take(12000))
                    output.append('\n')
                }
                item.mime == "application/pdf" || item.name.endsWith(".pdf", true) -> {
                    output.append("\n[PDF: ").append(item.name).append("]\n")
                    val pages = extractPdfPages(context, item.uri)
                    if (pages.isEmpty()) output.append("Could not read PDF pages on this device.\n")
                    pages.forEachIndexed { index, bitmap ->
                        val text = runCatching { recognize(recognizer, InputImage.fromBitmap(bitmap, 0)) }.getOrNull().orEmpty()
                        output.append("Page ").append(index + 1).append(": ").append(text.take(5000)).append('\n')
                        bitmap.recycle()
                    }
                }
                item.name.endsWith(".docx", true) -> {
                    output.append("\n[WORD DOCUMENT: ").append(item.name).append("]\n")
                    output.append(extractDocxText(context, item.uri).take(20000)).append('\n')
                }
                item.mime.startsWith("video/") -> {
                    output.append("\n[VIDEO: ").append(item.name).append("]\n")
                    val frames = extractVideoFrames(context, item.uri)
                    if (frames.isEmpty()) {
                        output.append("Could not read video frames on this device.\n")
                    } else {
                        frames.forEachIndexed { index, bitmap ->
                            val text = runCatching { recognize(recognizer, InputImage.fromBitmap(bitmap, 0)) }.getOrNull().orEmpty()
                            output.append("Frame ").append(index + 1).append(": ")
                                .append(if (text.isBlank()) "No readable text" else text.take(3000)).append('\n')
                            bitmap.recycle()
                        }
                    }
                }
            }
        }
    } finally {
        recognizer.close()
    }
    return output.toString().take(30000)
}

private suspend fun recognize(
    recognizer: com.google.mlkit.vision.text.TextRecognizer,
    image: InputImage
): String = suspendCancellableCoroutine { continuation ->
    recognizer.process(image)
        .addOnSuccessListener { result -> if (continuation.isActive) continuation.resume(result.text) }
        .addOnFailureListener { error -> if (continuation.isActive) continuation.resume("[OCR error: ${error.message}]") }
}

private fun extractVideoFrames(context: Context, uri: Uri): List<Bitmap> {
    val retriever = MediaMetadataRetriever()
    return try {
        retriever.setDataSource(context, uri)
        val durationMs = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
        if (durationMs <= 0L) return emptyList()
        val sampleCount = minOf(5, maxOf(1, (durationMs / 5000L).toInt() + 1))
        (0 until sampleCount).mapNotNull { index ->
            val timeMs = if (sampleCount == 1) 0L else (durationMs * index / sampleCount)
            retriever.getFrameAtTime(timeMs * 1000L, MediaMetadataRetriever.OPTION_CLOSEST_SYNC)
        }
    } catch (_: Exception) {
        emptyList()
    } finally {
        retriever.release()
    }
}

private fun extractPdfPages(context: Context, uri: Uri): List<Bitmap> {
    return try {
        context.contentResolver.openFileDescriptor(uri, "r")?.use { descriptor ->
            PdfRenderer(descriptor).use { renderer ->
                (0 until minOf(renderer.pageCount, 5)).mapNotNull { index ->
                    renderer.openPage(index).use { page ->
                        val bitmap = Bitmap.createBitmap(page.width, page.height, Bitmap.Config.ARGB_8888)
                        page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                        bitmap
                    }
                }
            }
        } ?: emptyList()
    } catch (_: Exception) { emptyList() }
}

private fun extractDocxText(context: Context, uri: Uri): String {
    return try {
        context.contentResolver.openInputStream(uri)?.use { input ->
            ZipInputStream(input).use { zip ->
                var entry = zip.nextEntry
                while (entry != null && entry.name != "word/document.xml") entry = zip.nextEntry
                if (entry == null) return ""
                val parser = org.xmlpull.v1.XmlPullParserFactory.newInstance().newPullParser()
                parser.setInput(zip, "UTF-8")
                val text = StringBuilder()
                var event = parser.eventType
                while (event != org.xmlpull.v1.XmlPullParser.END_DOCUMENT) {
                    if (event == org.xmlpull.v1.XmlPullParser.TEXT) text.append(parser.text).append(' ')
                    event = parser.next()
                }
                text.toString()
            }
        }.orEmpty()
    } catch (_: Exception) { "[Could not extract DOCX text]" }
}
