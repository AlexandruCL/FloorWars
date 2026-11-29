package com.floorwars.floorsensors.classifier

import com.floorwars.floorsensors.segmenter.Segment

// Pure Kotlin, no Android imports, so JUnit can test it off-device (plan 4.3).

enum class SegmentClass { STAIRS, ELEVATOR, OTHER }

// Why a segment got its class, so a rejection can be read back from a trace replay.
enum class Verdict(val segmentClass: SegmentClass) {
    STAIRS(SegmentClass.STAIRS),
    ELEVATOR(SegmentClass.ELEVATOR),
    SHAKE(SegmentClass.OTHER), // steps with no ascent
    BLOW(SegmentClass.OTHER), // brief rise with no steps
    NO_MATCH(SegmentClass.OTHER) // outside both the stairs and the elevator rows of plan 3.3
}

// Sent as classifier_version. A /config threshold override keeps it: the rules do not change.
const val CLASSIFIER_VERSION = "rules-1"

// The rules give no probability and only STAIRS segments are stored, so stair_prob is fixed.
const val RULES_STAIR_PROB = 1.0

class Classifier(val thresholds: ClassifierThresholds = ClassifierThresholds.DEFAULT) {
    fun classify(segment: Segment): SegmentClass = verdict(segment).segmentClass

    // The pressure-steps match is recomputed here, so an override of the steps-per-metre or
    // ascent bounds applies; the segmenter's own flag always uses the defaults.
    fun verdict(segment: Segment): Verdict = with(thresholds) {
        val s = segment
        when {
            s.steps > 0 && s.ascentM < minShakeFreeAscentM -> Verdict.SHAKE
            s.steps == 0 && s.durationS < maxBlowWindowS -> Verdict.BLOW
            stepsScored(s.steps, s.ascentM, thresholds) > 0 &&
                s.vertSpeedMps in minStairsSpeedMps..maxStairsSpeedMps &&
                s.durationS in minStairsWindowS..maxStairsWindowS -> Verdict.STAIRS
            s.vertSpeedMps > minElevatorSpeedMps &&
                s.stepsPerM < maxElevatorStepsPerM -> Verdict.ELEVATOR
            else -> Verdict.NO_MATCH
        }
    }

    // Plan 3.3 "Points awarded": the window's steps for stairs, none otherwise.
    fun points(segment: Segment): Int =
        if (classify(segment) == SegmentClass.STAIRS) segment.steps else 0
}
