package com.floorwars.floorsensors.classifier

import com.floorwars.floorsensors.TraceCsv
import com.floorwars.floorsensors.segmenter.Segmenter
import java.io.File
import java.util.Locale
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

// Trace replay (plan section 10, Week 2): segment and classify every recorded trace, print a confusion matrix.
// Reads only; never writes to fixtures/ or traces/.
class TraceReplayTest {
    // segments: one "VERDICT ascent duration speed steps" entry per segment, printed for misses.
    private data class Result(
        val file: String,
        val label: String,
        val placement: String,
        val device: String,
        val predicted: SegmentClass,
        val segments: List<String>
    )

    private val labels =
        listOf("stairs_up", "stairs_down", "elevator_up", "walk_flat", "shake", "blow")

    // Only a climb up scores; stairs_down and the non-climbs must come out as OTHER.
    private fun expected(label: String) = when (label) {
        "stairs_up" -> SegmentClass.STAIRS
        "elevator_up" -> SegmentClass.ELEVATOR
        else -> SegmentClass.OTHER
    }

    // A trace counts as a climb if any of its segments is one; stairs beat elevator.
    private fun traceClass(segments: List<SegmentClass>) = when {
        SegmentClass.STAIRS in segments -> SegmentClass.STAIRS
        SegmentClass.ELEVATOR in segments -> SegmentClass.ELEVATOR
        else -> SegmentClass.OTHER
    }

    // dir is relative to the repo root; Gradle runs unit tests from app/android/app.
    private fun replay(dir: String, classifier: Classifier = Classifier()): List<Result> {
        val folder = File("../../../$dir")
        // file,label,placement,device,floor_range,notes; only notes may hold a quoted comma, and it comes last.
        val rows = folder.resolve("labels.csv").readLines().drop(1).filter { it.isNotBlank() }
            .map { it.split(",", limit = 6) }
            .associateBy { it[0] }
        val files = folder.listFiles { f ->
            f.name.endsWith(".csv") && f.name != "labels.csv"
        }!!.sortedBy { it.name }
        assertTrue("no traces in $dir", files.isNotEmpty())
        assertEquals("$dir: CSV files vs labels.csv rows", rows.keys, files.map { it.name }.toSet())

        val segmenter = Segmenter()
        return files.map { file ->
            val trace = TraceCsv.read(file.readLines())
            val row = rows.getValue(file.name)
            val label = trace.metadata["label"]
            assertEquals("${file.name}: header label vs labels.csv", row[1], label)
            assertEquals(
                "${file.name}: header placement vs labels.csv",
                row[2],
                trace.metadata["placement"]
            )
            assertTrue("${file.name}: unknown label $label", label in labels)
            val segments = segmenter.segment(trace.pressure, trace.steps)
            val described = segments.map {
                "%s %.2f m %.1f s %.3f m/s %d steps".format(
                    Locale.US,
                    classifier.verdict(it),
                    it.ascentM,
                    it.durationS,
                    it.vertSpeedMps,
                    it.steps
                )
            }
            val predicted = traceClass(segments.map { classifier.classify(it) })
            val placement = trace.metadata.getValue("placement")
            Result(
                file.name,
                label!!,
                placement,
                trace.metadata.getValue("device_model"),
                predicted,
                described
            )
        }
    }

    private fun printMatrix(dir: String, results: List<Result>) {
        val classes = SegmentClass.entries
        val out = StringBuilder("\n")
        out.appendLine("Trace replay: $dir, ${results.size} files")
        out.append("%-12s".format("true label"))
        classes.forEach { out.append("%10s".format(it)) }
        out.appendLine("  expected")
        for (label in labels) {
            out.append("%-12s".format(label))
            for (c in classes) {
                out.append("%10d".format(results.count { it.label == label && it.predicted == c }))
            }
            out.appendLine("  ${expected(label)}")
        }
        scores(out, results)
        for (r in results.filter { it.predicted != expected(it.label) }) {
            val got = "expected ${expected(r.label)}, got ${r.predicted}"
            out.appendLine("miss ${r.file}: $got; ${r.segments}")
        }
        // Evaluation (Week 6): the same scores per device model and per placement, from the trace headers.
        for ((key, group) in results.groupBy { "device ${it.device}" }.toSortedMap() +
            results.groupBy { "placement ${it.placement}" }.toSortedMap()) {
            out.appendLine("$key, ${group.size} files")
            scores(out, group)
        }
        println(out)
    }

    private fun scores(out: StringBuilder, results: List<Result>) {
        out.appendLine("%-12s%16s%16s%16s".format("class", "precision", "recall", "f1"))
        for (c in SegmentClass.entries) {
            val hits = results.count { it.predicted == c && expected(it.label) == c }
            val predicted = results.count { it.predicted == c }
            val expectedCount = results.count { expected(it.label) == c }
            // F1 = 2PR/(P+R), which equals 2*hits/(predicted+expected) and stays defined when P or R is 0/0.
            val f1 = if (predicted + expectedCount == 0) {
                "n/a"
            } else {
                "%.2f".format(Locale.US, 2.0 * hits / (predicted + expectedCount))
            }
            out.appendLine(
                "%-12s%16s%16s%16s".format(
                    c,
                    ratio(hits, predicted),
                    ratio(hits, expectedCount),
                    f1
                )
            )
        }
    }

    private fun ratio(hits: Int, total: Int): String {
        if (total == 0) return "n/a (0/0)"
        return "%.2f (%d/%d)".format(Locale.US, hits.toDouble() / total, hits, total)
    }

    @Test
    fun syntheticFixtures() {
        // Not evaluation: generated data (fixtures/synthetic/README.md). Shown to catch regressions only.
        printMatrix("fixtures/synthetic", replay("fixtures/synthetic"))
    }

    @Test
    fun realTraces() {
        val results = replay("traces")
        printMatrix("traces", results)
        // The trace-replay gate. Only real data: synthetic numbers are not evaluation.
        val stairs = results.filter { it.predicted == SegmentClass.STAIRS }
        val hits = stairs.count { expected(it.label) == SegmentClass.STAIRS }
        assertTrue("traces/: no trace classified STAIRS", stairs.isNotEmpty())
        assertTrue(
            "traces/: STAIRS precision $hits/${stairs.size} is below $MIN_STAIRS_PRECISION",
            hits.toDouble() / stairs.size >= MIN_STAIRS_PRECISION
        )
    }

    @Test
    fun aConfigEqualToTheDefaultsGivesIdenticalResults() {
        // Tuning pass 2: the /config path must not move a single verdict when the numbers are equal.
        val equal =
            Classifier(ClassifierThresholds.fromConfig(ClassifierThresholdsTest.DEFAULT_CONFIG))
        for (dir in listOf("traces", "fixtures/synthetic")) {
            val overridden = replay(dir, equal)
            printMatrix("$dir with an equal /config override", overridden)
            assertEquals(dir, replay(dir), overridden)
        }
    }

    companion object {
        // Points ride on STAIRS; with 3 real stairs traces one false STAIRS gives <= 0.75: CI fails.
        const val MIN_STAIRS_PRECISION = 0.9
    }
}
