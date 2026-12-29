package ai.wanimoo.ask

import android.content.Context
import org.json.JSONObject
import java.io.File

/** Local bounded experience memory; retrieves examples without changing model weights. */
internal class LearningMemory(context: Context) {
    private val file = File(context.filesDir, "wanimo_learning.jsonl")
    private val maxRecords = 200

    @Synchronized fun record(question: String, answer: String) {
        val q = sanitize(question).take(3000)
        val a = sanitize(answer).take(8000)
        if (q.length < 4 || a.length < 8) return
        file.appendText(JSONObject()
            .put("time", System.currentTimeMillis())
            .put("question", q)
            .put("answer", a)
            .put("rating", "unrated").toString() + "\n")
        trim()
    }

    @Synchronized fun rate(question: String, helpful: Boolean) {
        val rows = readRows()
        val target = rows.indexOfLast { it.optString("question") == sanitize(question).take(3000) }
        if (target < 0) return
        rows[target].put("rating", if (helpful) "helpful" else "not_helpful")
        rewrite(rows)
    }

    @Synchronized fun recall(query: String, limit: Int = 3): String {
        val terms = tokens(query)
        if (terms.isEmpty() || !file.isFile) return ""
        return readRows().mapNotNull { row ->
            val q = row.optString("question")
            val a = row.optString("answer")
            if (row.optString("rating") == "not_helpful") return@mapNotNull null
            val score = tokens(q + " " + a).intersect(terms).size
            if (score == 0) null else Triple(score, row.optString("rating"), q to a)
        }.sortedWith(compareByDescending<Triple<Int, String, Pair<String, String>>> { it.first }
            .thenByDescending { it.second == "helpful" })
            .take(limit)
            .joinToString("\n\n") { item ->
                val pair = item.third
                "Earlier " + (if (item.second == "helpful") "helpful" else "unrated") +
                    " experience:\nRequest: " + pair.first + "\nOutcome: " + pair.second.take(1800)
            }
    }

    private fun sanitize(value: String): String {
        val pattern = Regex("(?i)(api[_-]?key|password|token|secret|private[_-]?key)\\s*[:=]\\s*[^\\s,;]+")
        return pattern.replace(value, "[REDACTED]")
    }

    private fun tokens(value: String): Set<String> =
        Regex("[a-zA-Z][a-zA-Z0-9_]{2,}").findAll(value.lowercase()).map { it.value }.toSet()

    private fun readRows(): MutableList<JSONObject> = runCatching {
        if (!file.isFile) return@runCatching mutableListOf()
        file.readLines().takeLast(maxRecords)
            .mapNotNull { runCatching { JSONObject(it) }.getOrNull() }.toMutableList()
    }.getOrDefault(mutableListOf())

    private fun trim() {
        if (!file.isFile) return
        val lines = file.readLines()
        if (lines.size > maxRecords || file.length() > 2_000_000L) {
            val retained = lines.takeLast(maxRecords)
            file.writeText(if (retained.isEmpty()) "" else retained.joinToString("\n") + "\n")
        }
    }

    private fun rewrite(rows: List<JSONObject>) {
        file.writeText(rows.takeLast(maxRecords).joinToString("\n") { it.toString() } +
            if (rows.isEmpty()) "" else "\n")
    }
}
