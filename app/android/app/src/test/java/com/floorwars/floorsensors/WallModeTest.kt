package com.floorwars.floorsensors

import android.app.Activity
import android.content.pm.ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
import android.content.pm.ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
import android.os.Looper
import android.view.WindowManager
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

// SDK 34 because CI runs JDK 17 (see RoomSegmentOutboxTest).
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class WallModeTest {
    private val activity = Robolectric.buildActivity(Activity::class.java).setup().get()

    private fun keepsScreenOn() =
        (activity.window.attributes.flags and WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) != 0

    @Test
    fun onKeepsTheScreenOnInLandscapeAndOffUndoesBoth() {
        WallMode.set(activity, true)
        assertEquals(true, keepsScreenOn())
        assertEquals(SCREEN_ORIENTATION_SENSOR_LANDSCAPE, activity.requestedOrientation)

        WallMode.set(activity, false)
        assertEquals(false, keepsScreenOn())
        assertEquals(SCREEN_ORIENTATION_UNSPECIFIED, activity.requestedOrientation)
    }

    @Test
    fun aCallFromAnotherThreadRunsOnTheUiThread() {
        val caller = Thread { WallMode.set(activity, true) }
        caller.start()
        caller.join()
        assertEquals(false, keepsScreenOn())
        shadowOf(Looper.getMainLooper()).idle()
        assertEquals(true, keepsScreenOn())
        assertEquals(SCREEN_ORIENTATION_SENSOR_LANDSCAPE, activity.requestedOrientation)
    }

    @Test
    fun noActivityDoesNothing() = WallMode.set(null, true)
}
