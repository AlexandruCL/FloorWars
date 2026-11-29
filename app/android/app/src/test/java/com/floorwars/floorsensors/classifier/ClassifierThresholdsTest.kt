package com.floorwars.floorsensors.classifier

import com.floorwars.floorsensors.segmenter.Segment
import org.junit.Assert.assertEquals
import org.junit.Test

class ClassifierThresholdsTest {
    private val d = ClassifierThresholds.DEFAULT

    private fun override(vararg fields: Pair<String, Any?>) =
        ClassifierThresholds.fromConfig(mapOf(*fields))

    @Test
    fun defaultsEqualTheOldConstants() {
        // The values of Classifier.kt and ScoringThresholds before W5-3; a change here is a tuning.
        assertEquals(0.1, d.minStairsSpeedMps, 0.0)
        assertEquals(0.9, d.maxStairsSpeedMps, 0.0)
        assertEquals(5.0, d.minStairsWindowS, 0.0)
        assertEquals(180.0, d.maxStairsWindowS, 0.0)
        assertEquals(0.5, d.minElevatorSpeedMps, 0.0)
        assertEquals(1.0, d.maxElevatorStepsPerM, 0.0)
        assertEquals(4.0, d.minStepsPerMetre, 0.0)
        assertEquals(10.0, d.maxStepsPerMetre, 0.0)
        assertEquals(2.0, d.minAscentM, 0.0)
        assertEquals(120.0, d.maxAscentM, 0.0)
        assertEquals(5.0, d.maxBlowWindowS, 0.0)
        assertEquals(2.0, d.minShakeFreeAscentM, 0.0)
        assertEquals("rules-1", CLASSIFIER_VERSION)
    }

    @Test
    fun aConfigEqualToTheDefaultsGivesTheDefaults() {
        assertEquals(d, ClassifierThresholds.fromConfig(DEFAULT_CONFIG))
    }

    @Test
    fun eachFieldOverrides() {
        val cases = listOf(
            "stairs_vert_speed_min_mps" to 0.2 to d.copy(minStairsSpeedMps = 0.2),
            "stairs_vert_speed_max_mps" to 1.1 to d.copy(maxStairsSpeedMps = 1.1),
            "elevator_vert_speed_min_mps" to 0.7 to d.copy(minElevatorSpeedMps = 0.7),
            "stairs_steps_per_m_min" to 3.5 to d.copy(minStepsPerMetre = 3.5),
            "stairs_steps_per_m_max" to 12 to d.copy(maxStepsPerMetre = 12.0),
            "elevator_steps_per_m_max" to 0.5 to d.copy(maxElevatorStepsPerM = 0.5),
            "stairs_window_min_s" to 4 to d.copy(minStairsWindowS = 4.0),
            "stairs_window_max_s" to 240.0 to d.copy(maxStairsWindowS = 240.0),
            "min_ascent_m" to 1.5 to d.copy(minAscentM = 1.5),
            "max_ascent_m" to 200L to d.copy(maxAscentM = 200.0)
        )
        for ((field, expected) in cases) {
            assertEquals(field.first, expected, override(field))
        }
        // The derived rules follow their sources.
        assertEquals(4.0, override("stairs_window_min_s" to 4).maxBlowWindowS, 0.0)
        assertEquals(1.5, override("min_ascent_m" to 1.5).minShakeFreeAscentM, 0.0)
    }

    @Test
    fun missingFieldsKeepTheDefaults() {
        assertEquals(d, ClassifierThresholds.fromConfig(emptyMap()))
        assertEquals(d.copy(minAscentM = 3.0), override("min_ascent_m" to 3.0))
    }

    @Test
    fun aValueThatIsNotAFiniteNumberKeepsTheDefault() {
        val notFinite =
            listOf(
                Double.NaN,
                Double.POSITIVE_INFINITY,
                Double.NEGATIVE_INFINITY,
                "0.2",
                true,
                null
            )
        for (bad in notFinite) {
            assertEquals("$bad", d, override("stairs_vert_speed_min_mps" to bad))
        }
    }

    @Test
    fun aValueOutsideItsBoundsKeepsTheDefault() {
        val outside = listOf(
            "stairs_vert_speed_min_mps" to -0.01,
            "stairs_vert_speed_max_mps" to 5.01,
            "elevator_vert_speed_min_mps" to 5.01,
            "stairs_steps_per_m_min" to -0.01,
            "stairs_steps_per_m_max" to 20.01,
            "elevator_steps_per_m_max" to 20.01,
            "stairs_window_min_s" to 0.99,
            "stairs_window_max_s" to 600.01,
            "min_ascent_m" to 0.49,
            "max_ascent_m" to 500.01
        )
        for (field in outside) {
            assertEquals(field.first, d, override(field))
        }
        // The bounds themselves are allowed.
        assertEquals(
            d.copy(minElevatorSpeedMps = 5.0),
            override("elevator_vert_speed_min_mps" to 5)
        )
        assertEquals(d.copy(minStepsPerMetre = 0.0), override("stairs_steps_per_m_min" to 0))
        assertEquals(d.copy(maxStairsWindowS = 600.0), override("stairs_window_max_s" to 600))
        assertEquals(d.copy(minAscentM = 0.5), override("min_ascent_m" to 0.5))
    }

    @Test
    fun aPairWithMinAboveMaxKeepsBothDefaults() {
        // Both overridden and crossed.
        assertEquals(
            d,
            override(
                "stairs_vert_speed_min_mps" to 0.8,
                "stairs_vert_speed_max_mps" to 0.3
            )
        )
        assertEquals(d, override("stairs_steps_per_m_min" to 9, "stairs_steps_per_m_max" to 5))
        assertEquals(d, override("stairs_window_min_s" to 100, "stairs_window_max_s" to 50))
        assertEquals(d, override("min_ascent_m" to 50, "max_ascent_m" to 10))
        // One side overridden past the other side's default.
        assertEquals(d, override("stairs_vert_speed_min_mps" to 1.0))
        assertEquals(d, override("stairs_steps_per_m_max" to 3))
        assertEquals(d, override("stairs_window_min_s" to 200))
        assertEquals(d, override("max_ascent_m" to 1.5))
        // Equal is not above; the other pairs keep their overrides.
        assertEquals(
            d.copy(minStepsPerMetre = 6.0, maxStepsPerMetre = 6.0, minAscentM = 3.0),
            override(
                "stairs_steps_per_m_min" to 6,
                "stairs_steps_per_m_max" to 6,
                "min_ascent_m" to 3,
                "stairs_window_min_s" to 100,
                "stairs_window_max_s" to 50
            )
        )
    }

    @Test
    fun unknownFieldsAreIgnored() {
        assertEquals(d, override("stairs_speed_min" to 0.3, "future_rule" to 7))
    }

    @Test
    fun anOverrideChangesTheVerdict() {
        // 3 steps per metre over 10 m in 50 s: below the default 4, inside an override of 3.
        val s = Segment(
            startNanos = 0,
            endNanos = 50_000_000_000,
            ascentM = 10.0,
            durationS = 50.0,
            vertSpeedMps = 0.2,
            steps = 30,
            stepsPerM = 3.0,
            pressureStepsMatch = false // as the segmenter flags it under the defaults
        )
        assertEquals(Verdict.NO_MATCH, Classifier().verdict(s))
        val tuned = Classifier(override("stairs_steps_per_m_min" to 3))
        assertEquals(Verdict.STAIRS, tuned.verdict(s))
        assertEquals(30, stepsScored(30, 10.0, tuned.thresholds))
    }

    companion object {
        // A GET /config thresholds object whose values equal the defaults, as the server sends it.
        val DEFAULT_CONFIG: Map<String, Any?> = mapOf(
            "stairs_vert_speed_min_mps" to 0.1,
            "stairs_vert_speed_max_mps" to 0.9,
            "elevator_vert_speed_min_mps" to 0.5,
            "stairs_steps_per_m_min" to 4,
            "stairs_steps_per_m_max" to 10,
            "elevator_steps_per_m_max" to 1,
            "stairs_window_min_s" to 5,
            "stairs_window_max_s" to 180,
            "min_ascent_m" to 2,
            "max_ascent_m" to 120
        )
    }
}
