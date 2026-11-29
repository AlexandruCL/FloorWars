package com.floorwars.floorsensors

import java.io.File

// Deletes a file only when it lies inside the app's cache directory. A relative path is taken
// from the cache directory; ".." and symlinks that leave it are refused.
object CacheFiles {
    fun resolveInside(cacheDir: File, path: String): File? {
        val root = cacheDir.canonicalFile
        val target = (File(path).takeIf { it.isAbsolute } ?: File(root, path)).canonicalFile
        return target.takeIf { it.path.startsWith(root.path + File.separator) }
    }

    // True when a file was deleted. Throws SecurityException for a path outside the cache.
    fun delete(cacheDir: File, path: String): Boolean {
        val file = resolveInside(cacheDir, path)
            ?: throw SecurityException("Path is outside the cache directory")
        return file.isFile && file.delete()
    }
}
