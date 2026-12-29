package ai.wanimoo.ask

import org.junit.Assert.*
import org.junit.Test

class AdaptiveWorkEngineTest {
    @Test fun detectsAndroidEnvironmentAndImprovementMode() {
        val plan = AdaptiveWorkEngine.plan("Improve this Android Kotlin app")
        assertEquals("Android", plan.environment)
        assertEquals("improve", plan.mode)
        assertTrue(plan.steps.any { it.contains("patch", ignoreCase = true) })
    }

    @Test fun detectsPythonAndDebugMode() {
        val plan = AdaptiveWorkEngine.plan("Debug this Python exception")
        assertEquals("Python / ML", plan.environment)
        assertEquals("debug", plan.mode)
    }

    @Test fun gatesDeploymentRequests() {
        assertTrue(AdaptiveWorkEngine.plan("Deploy the release").requiresApproval)
    }

    @Test fun boundsRepairCycles() {
        assertEquals(2, AdaptiveWorkEngine.plan("Improve my web app").maxRepairAttempts)
    }
}
