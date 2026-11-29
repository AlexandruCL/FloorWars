package com.floorwars.floorsensors

import android.content.Context
import com.floorwars.floorsensors.classifier.ClassifierThresholds
import org.json.JSONException
import org.json.JSONObject

// The last GET /config body, kept natively: the service reads it on start, also when JS is not running.
object ClassifierThresholdsStore {
    private const val PREFS = "floor_sensors_classifier"
    private const val CONFIG_JSON = "config_json"

    private fun prefs(context: Context) =
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun save(context: Context, configJson: String) {
        prefs(context).edit().putString(CONFIG_JSON, configJson).commit()
    }

    // The defaults when nothing is stored or the stored body is unreadable.
    fun load(context: Context): ClassifierThresholds =
        parse(prefs(context).getString(CONFIG_JSON, null))

    fun parse(configJson: String?): ClassifierThresholds {
        val thresholds = try {
            JSONObject(configJson ?: return ClassifierThresholds.DEFAULT)
                .optJSONObject("thresholds")
        } catch (e: JSONException) {
            null
        } ?: return ClassifierThresholds.DEFAULT
        val fields = thresholds.keys().asSequence().associateWith { thresholds.opt(it) }
        return ClassifierThresholds.fromConfig(fields)
    }

    fun clear(context: Context) {
        prefs(context).edit().clear().commit()
    }
}
