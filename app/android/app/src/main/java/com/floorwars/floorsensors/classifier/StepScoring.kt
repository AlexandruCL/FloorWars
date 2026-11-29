package com.floorwars.floorsensors.classifier

// Anti-cheat core: a segment scores its steps only when steps and pressure change agree.
// Steps without ascent (shake, flat walk) and ascent without steps (elevator) score zero.
fun stepsScored(
    steps: Int,
    ascentM: Double,
    t: ClassifierThresholds = ClassifierThresholds.DEFAULT
): Int = with(t) {
    if (steps <= 0 || ascentM.isNaN() || ascentM !in minAscentM..maxAscentM) return 0
    val stepsPerMetre = steps / ascentM
    if (stepsPerMetre in minStepsPerMetre..maxStepsPerMetre) steps else 0
}
