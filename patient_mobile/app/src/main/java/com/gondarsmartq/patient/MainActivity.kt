package com.gondarsmartq.patient

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.gondarsmartq.patient.core.navigation.GondarSmartQNavHost
import com.gondarsmartq.patient.core.ui.theme.GondarSmartQTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            GondarSmartQTheme {
                GondarSmartQNavHost()
            }
        }
    }
}
