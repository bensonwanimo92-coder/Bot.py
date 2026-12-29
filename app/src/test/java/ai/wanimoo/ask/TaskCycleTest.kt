package ai.wanimoo.ask

import org.junit.Assert.*
import org.junit.Test

class TaskCycleTest {
    @Test fun explanationPlanHasConcreteStages() {
        val plan = TaskCycle.plan("Explain what a variable is")
        assertEquals("explanation", plan.kind)
        assertTrue(plan.steps.size >= 3)
        assertFalse(plan.approvalRequired)
    }

    @Test fun debugPlanRequestsEvidence() {
        val plan = TaskCycle.plan("Debug this exception in my code")
        assertEquals("debug", plan.kind)
        assertTrue(plan.needsContext)
        assertTrue(plan.steps.any { it.contains("error", ignoreCase = true) || it.contains("failure", ignoreCase = true) })
    }

    @Test fun knownQuestionUsesOfflineKnowledgeWithoutCallingModel() {
        var modelCalled = false
        val answer = TaskCycle.respond("What is a variable?") {
            modelCalled = true
            "wrong model answer"
        }
        assertFalse(modelCalled)
        assertTrue(answer.contains("Offline coding knowledge"))
        assertTrue(answer.contains("variable", ignoreCase = true))
    }

    @Test fun unknownQuestionUsesModelAndLabelsItsSource() {
        val answer = TaskCycle.respond("Explain dependency injection in Android") {
            "Dependency injection supplies an object's dependencies from outside."
        }
        assertTrue(answer.contains("On-device model (experimental)"))
        assertTrue(answer.contains("dependency", ignoreCase = true))
    }

    @Test fun sensitiveActionsStopForApproval() {
        var modelCalled = false
        val answer = TaskCycle.respond("Deploy this app to production") {
            modelCalled = true
            "deployed"
        }
        assertFalse(modelCalled)
        assertTrue(answer.contains("explicit approval"))
    }

    @Test fun unreadableModelOutputIsRejected() {
        val answer = TaskCycle.respond("Explain an unfamiliar topic") { "\u0000\u0000" }
        assertTrue(answer.contains("couldn't produce a reliable answer"))
    }
}
