package com.friday.assistant.data.local

import android.content.Context

class SessionStore(context: Context) {
    private val prefs = context.getSharedPreferences("friday_prefs", Context.MODE_PRIVATE)

    var serverUrl: String
        get() = prefs.getString("server_url", "http://10.0.2.2:8080") ?: "http://10.0.2.2:8080"
        set(value) = prefs.edit().putString("server_url", value.trimEnd('/')).apply()

    var jwtToken: String
        get() = prefs.getString("jwt_token", "") ?: ""
        set(value) = prefs.edit().putString("jwt_token", value).apply()

    var selectedModel: String
        get() = prefs.getString("selected_model", "auto") ?: "auto"
        set(value) = prefs.edit().putString("selected_model", value).apply()
}
