package com.floorwars.floorsensors

import android.app.Activity
import android.content.pm.ActivityInfo
import android.view.WindowManager

// The wall view (W6-2): keep the screen on and turn to landscape; off restores both.
object WallMode {
    fun set(activity: Activity?, on: Boolean) {
        activity?.runOnUiThread {
            if (on) {
                activity.window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
            } else {
                activity.window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                activity.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
            }
        }
    }
}
