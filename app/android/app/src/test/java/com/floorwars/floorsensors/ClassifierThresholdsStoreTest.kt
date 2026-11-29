package com.floorwars.floorsensors

import com.floorwars.floorsensors.classifier.ClassifierThresholds
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

// Robolectric for org.json and SharedPreferences. SDK 34 because CI runs JDK 17.
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class ClassifierThresholdsStoreTest {
    private val context = RuntimeEnvironment.getApplication()
    private val body = """{"version":"rules-1","thresholds":{"stairs_steps_per_m_min":3,""" +
        """"stairs_window_max_s":240.5,"elevator_vert_speed_min_mps":"fast","new_rule":1}}"""
    private val tuned = ClassifierThresholds.DEFAULT.copy(
        minStepsPerMetre = 3.0,
        maxStairsWindowS = 240.5
    )

    @After
    fun clear() = ClassifierThresholdsStore.clear(context)

    @Test
    fun nothingStoredLoadsTheDefaults() {
        assertEquals(ClassifierThresholds.DEFAULT, ClassifierThresholdsStore.load(context))
    }

    @Test
    fun aConfigBodyIsParsedWithTheOverrideRules() {
        assertEquals(tuned, ClassifierThresholdsStore.parse(body))
    }

    @Test
    fun persistedThresholdsSurviveAServiceRestart() {
        ClassifierThresholdsStore.save(context, body)
        // The store keeps nothing in memory: FloorSensorsService.startDetecting loads it from disk.
        assertEquals(tuned, ClassifierThresholdsStore.load(RuntimeEnvironment.getApplication()))
    }

    @Test
    fun aNewBodyReplacesTheOldOne() {
        ClassifierThresholdsStore.save(context, body)
        ClassifierThresholdsStore.save(
            context,
            """{"version":"rules-1","thresholds":{"min_ascent_m":3}}"""
        )
        assertEquals(
            ClassifierThresholds.DEFAULT.copy(minAscentM = 3.0),
            ClassifierThresholdsStore.load(context)
        )
    }

    @Test
    fun anUnreadableBodyGivesTheDefaults() {
        for (bad in listOf(
            "",
            "not json",
            "[]",
            """{"version":"rules-1"}""",
            """{"thresholds":5}"""
        )) {
            assertEquals(bad, ClassifierThresholds.DEFAULT, ClassifierThresholdsStore.parse(bad))
        }
    }
}
