package ai.wanimoo.ask

/**
 * Adaptive work-cycle policy. It helps the model select a workflow from the
 * user's request and keeps autonomous work bounded and approval-gated.
 * It does not grant shell, network, or unrestricted device access.
 */
internal object AdaptiveWorkEngine {
    data class WorkPlan(
        val environment: String,
        val mode: String,
        val steps: List<String>,
        val maxRepairAttempts: Int = 2,
        val requiresApproval: Boolean = false
    )

    fun plan(request: String): WorkPlan {
        val q = request.lowercase()
        val environment = when {
            listOf("android", "kotlin", "gradle", "apk", "jetpack compose").any(q::contains) -> "Android"
            listOf("python", "pip", "pytorch", "tensorflow", "colab").any(q::contains) -> "Python / ML"
            listOf("html", "css", "javascript", "typescript", "react", "website", "web app").any(q::contains) -> "Web"
            listOf("sql", "database", "firestore", "sqlite", "postgres").any(q::contains) -> "Database"
            listOf("2d", "3d", "floor plan", "architecture", "drawing", "image").any(q::contains) -> "Design / visual planning"
            else -> "General / unknown"
        }
        val mode = when {
            listOf("error", "crash", "failed", "exception", "not working", "bug").any(q::contains) -> "debug"
            listOf("improve", "optimize", "refactor", "upgrade", "better itself", "self improve").any(q::contains) -> "improve"
            listOf("create", "build", "implement", "write", "add feature").any(q::contains) -> "build"
            listOf("plan", "design", "architecture").any(q::contains) -> "plan"
            else -> "answer"
        }
        val gated = listOf("delete", "publish", "deploy", "release", "payment", "secret", "password", "credential").any(q::contains)
        val steps = when (mode) {
            "debug" -> listOf("Collect exact error and relevant files", "Trace the failure", "Propose the smallest fix", "Define a verification check")
            "improve" -> listOf("Inspect current implementation and constraints", "Identify measurable weaknesses", "Propose a minimal patch", "Review risks and compatibility", "Run permitted checks after approval", "Repeat repair at most twice")
            "build" -> listOf("Clarify expected behaviour", "Inspect related project files", "Design the change", "Prepare a reviewable patch", "Verify with permitted checks")
            "plan" -> listOf("Identify goals and constraints", "Choose a suitable approach", "Break work into stages", "List risks and validation")
            else -> listOf("Identify the environment and intent", "Answer with assumptions and limitations")
        }
        return WorkPlan(environment, mode, steps, requiresApproval = gated)
    }

    fun prompt(request: String, workspace: String): String {
        val p = plan(request)
        return buildString {
            append("You are Wanimo, an adaptive coding and project assistant.\n")
            append("DETECTED ENVIRONMENT: ").append(p.environment).append("\n")
            append("WORK MODE: ").append(p.mode).append("\n")
            append("WORK CYCLE (bounded):\n")
            p.steps.forEachIndexed { i, step -> append(i + 1).append(". ").append(step).append("\n") }
            append("LIMITS: Never claim a file was changed, a command ran, a test passed, or learning persisted unless the host confirms it. ")
            append("Do not execute arbitrary shell commands, access secrets, deploy, publish, or delete. ")
            append("For code improvements, return a complete proposed file or a unified diff and wait for explicit approval. ")
            append("Maximum repair attempts: ").append(p.maxRepairAttempts).append(".\n")
            if (workspace.isNotBlank()) append("PROJECT INVENTORY:\n").append(workspace).append("\n")
            append("USER REQUEST:\n").append(request)
        }
    }
}
