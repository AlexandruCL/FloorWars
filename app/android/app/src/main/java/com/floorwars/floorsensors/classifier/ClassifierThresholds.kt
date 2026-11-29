package com.floorwars.floorsensors.classifier

// Every rules-classifier threshold. The defaults are the plan 3.3 starting values as tuned in
// Kotlin; GET /config may override them at runtime (fromConfig) without changing rules-1.
data class ClassifierThresholds(
    val minStairsSpeedMps: Double = 0.1, // inclusive
    val maxStairsSpeedMps: Double = 0.9, // inclusive
    val minStairsWindowS: Double = 5.0, // inclusive
    val maxStairsWindowS: Double = 180.0, // inclusive
    // Exclusive. Was 1.0, which missed both real rides at 0.586 and 0.693 m/s (docs/evaluation.md).
    val minElevatorSpeedMps: Double = 0.5,
    val maxElevatorStepsPerM: Double = 1.0, // exclusive: "below 1", as validator check 9
    val minStepsPerMetre: Double = 4.0, // inclusive, also for the pressure-steps match
    val maxStepsPerMetre: Double = 10.0,
    val minAscentM: Double = 2.0,
    val maxAscentM: Double = 120.0
) {
    // Not in the 3.3 table: a no-step rise shorter than any stairs window is a blow bump, not a lift.
    val maxBlowWindowS get() = minStairsWindowS // exclusive

    // Steps over less than this ascent are a shake; equals the validator's FLAT_MAX_ASCENT_M.
    val minShakeFreeAscentM get() = minAscentM

    companion object {
        val DEFAULT = ClassifierThresholds()

        // ClassifierConfig.thresholds from GET /config. A field that is missing, not a number or
        // outside its bounds keeps the default; a pair with min > max keeps both defaults.
        fun fromConfig(fields: Map<String, Any?>): ClassifierThresholds = with(OverrideBounds) {
            val d = DEFAULT

            // NaN and the infinities fall outside every bounds range.
            fun value(name: String, default: Double, min: Double, max: Double): Double {
                val v = (fields[name] as? Number)?.toDouble() ?: return default
                return if (v in min..max) v else default
            }
            fun pair(
                names: Pair<String, String>,
                defaults: Pair<Double, Double>,
                min: Double,
                max: Double
            ): Pair<Double, Double> {
                val lo = value(names.first, defaults.first, min, max)
                val hi = value(names.second, defaults.second, min, max)
                return if (lo <= hi) lo to hi else defaults
            }
            val speed = pair(
                "stairs_vert_speed_min_mps" to "stairs_vert_speed_max_mps",
                d.minStairsSpeedMps to d.maxStairsSpeedMps,
                MIN_SPEED_MPS,
                MAX_SPEED_MPS
            )
            val window = pair(
                "stairs_window_min_s" to "stairs_window_max_s",
                d.minStairsWindowS to d.maxStairsWindowS,
                MIN_WINDOW_S,
                MAX_WINDOW_S
            )
            val stepsPerM = pair(
                "stairs_steps_per_m_min" to "stairs_steps_per_m_max",
                d.minStepsPerMetre to d.maxStepsPerMetre,
                MIN_STEPS_PER_M,
                MAX_STEPS_PER_M
            )
            val ascent = pair(
                "min_ascent_m" to "max_ascent_m",
                d.minAscentM to d.maxAscentM,
                MIN_ASCENT_M,
                MAX_ASCENT_M
            )
            ClassifierThresholds(
                minStairsSpeedMps = speed.first,
                maxStairsSpeedMps = speed.second,
                minStairsWindowS = window.first,
                maxStairsWindowS = window.second,
                minElevatorSpeedMps = value(
                    "elevator_vert_speed_min_mps",
                    d.minElevatorSpeedMps,
                    MIN_SPEED_MPS,
                    MAX_SPEED_MPS
                ),
                maxElevatorStepsPerM = value(
                    "elevator_steps_per_m_max",
                    d.maxElevatorStepsPerM,
                    MIN_STEPS_PER_M,
                    MAX_STEPS_PER_M
                ),
                minStepsPerMetre = stepsPerM.first,
                maxStepsPerMetre = stepsPerM.second,
                minAscentM = ascent.first,
                maxAscentM = ascent.second
            )
        }
    }
}

// Inclusive bounds for a /config override (Cristea's decisions, 2026-11-26 and 2026-11-29).
object OverrideBounds {
    const val MIN_SPEED_MPS = 0.0
    const val MAX_SPEED_MPS = 5.0
    const val MIN_STEPS_PER_M = 0.0
    const val MAX_STEPS_PER_M = 20.0
    const val MIN_WINDOW_S = 1.0

    // Below the live segmenter's 240 s window (LiveSegmenterParams.WINDOW_S), 2026-11-29.
    const val MAX_WINDOW_S = 200.0
    const val MIN_ASCENT_M = 0.5
    const val MAX_ASCENT_M = 500.0
}
