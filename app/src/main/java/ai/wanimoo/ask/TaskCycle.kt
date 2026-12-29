package ai.wanimoo.ask

/**
 * A transparent, deterministic task orchestration layer around the language
 * model. It creates a concise plan, selects the right response path, checks
 * output quality, and never claims that files or tests were changed/run.
 */
internal object TaskCycle {
    data class Plan(
        val kind: String,
        val steps: List<String>,
        val needsContext: Boolean,
        val approvalRequired: Boolean
    )

    fun plan(question: String): Plan {
        val q = question.lowercase()
        val debug = listOf("error", "exception", "crash", "not working", "debug", "stack trace").any { it in q }
        val build = listOf("write", "create", "implement", "build", "make", "code", "program").any { it in q }
        val explain = listOf("what is", "explain", "how does", "why", "difference between").any { it in q }
        val kind = when {
            debug -> "debug"
            build -> "implementation"
            explain -> "explanation"
            else -> "question"
        }
        val steps = when (kind) {
            "debug" -> listOf("Identify the observed failure", "Request or inspect the relevant code and complete error", "Trace the likely cause", "Propose a minimal fix", "Define a test that can confirm the fix")
            "implementation" -> listOf("Restate the required behaviour", "Identify inputs, outputs and constraints", "Choose an implementation approach", "Produce code with a short explanation", "List checks needed before claiming it works")
            "explanation" -> listOf("Identify the concept being asked about", "Explain it in plain language", "Give a small relevant example", "State an important limitation or common mistake")
            else -> listOf("Interpret the question", "Answer directly", "State assumptions or missing information")
        }
        val sensitive = listOf("delete", "remove all", "deploy", "publish", "send money", "payment", "password", "secret", "credential").any { it in q }
        return Plan(kind, steps, needsContext = debug, approvalRequired = sensitive)
    }

    fun respond(question: String, model: (String) -> String): String {
        val plan = plan(question)
        if (plan.approvalRequired) {
            return "I can help plan this, but I will not perform a destructive, publishing, deployment, payment, or credential-related action without your explicit approval of the exact action.\n\nPlan:\n" +
                plan.steps.joinToString("\n") { "• $it" }
        }

        val known = CodingKnowledge.answer(question)
        val modelPrompt = buildString {
            append("You are Ask Wanimo, a careful coding assistant. Answer directly. Do not invent tests or claim code was executed. If information is missing, say what is needed.\\n")
            append("TASK TYPE: ").append(plan.kind).append("\\n")
            append("PLAN:\\n").append(plan.steps.joinToString("\\n") { "- $it" })
            append("\\nUSER REQUEST:\\n").append(question)
        }
        val raw = known ?: runCatching { model(modelPrompt) }.getOrElse {
            "I could not complete inference: ${it.message ?: it.javaClass.simpleName}"
        }
        val clean = raw.trim()
        val unusable = clean.length < 3 ||
            clean.any { it.code == 0 || (it.code < 32 && it != '\n' && it != '\t') } ||
            Regex("""(.)\1{5,}""").containsMatchIn(clean)
        if (unusable) {
            return "I couldn't produce a reliable answer. I won't invent one. Please share the programming language, relevant code, and the exact error or expected result."
        }

        val source = if (known != null) "Offline coding knowledge" else "On-device model (experimental)"
        val planText = plan.steps.joinToString("\n") { "• $it" }
        val followUp = if (plan.needsContext) {
            "\n\nTo diagnose this properly, include the full error text and the code around the failing line."
        } else ""
        return "Approach:\n$planText\n\nAnswer ($source):\n$clean$followUp"
    }
}
