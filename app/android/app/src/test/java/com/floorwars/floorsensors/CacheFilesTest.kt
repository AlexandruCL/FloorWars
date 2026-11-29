package com.floorwars.floorsensors

import java.io.File
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class CacheFilesTest {
    @get:Rule
    val tmp = TemporaryFolder()

    @Test
    fun deletesAFileInsideTheCacheDir() {
        val cache = tmp.newFolder("cache")
        val file = File(
            File(cache, "Download").apply {
                mkdirs()
            },
            "export.json"
        ).apply { writeText("{}") }
        assertTrue(CacheFiles.delete(cache, "Download/export.json"))
        assertFalse(file.exists())
    }

    @Test
    fun refusesAPathOutsideTheCacheDir() {
        val cache = tmp.newFolder("cache")
        val outside = tmp.newFile("secret.txt")
        assertThrows(SecurityException::class.java) {
            CacheFiles.delete(cache, outside.absolutePath)
        }
        assertThrows(SecurityException::class.java) { CacheFiles.delete(cache, "../secret.txt") }
        assertTrue(outside.exists())
    }

    @Test
    fun refusesTheCacheDirItself() {
        val cache = tmp.newFolder("cache")
        assertThrows(SecurityException::class.java) { CacheFiles.delete(cache, ".") }
    }

    @Test
    fun aMissingFileIsNotAnError() {
        val cache = tmp.newFolder("cache")
        assertFalse(CacheFiles.delete(cache, "Download/none.json"))
    }
}
