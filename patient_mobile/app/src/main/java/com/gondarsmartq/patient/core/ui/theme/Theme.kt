package com.gondarsmartq.patient.core.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable

private val LightColorScheme = lightColorScheme(
    primary = PrimaryForestTeal,
    onPrimary = OnPrimaryWhite,
    primaryContainer = PrimaryContainerMint,
    onPrimaryContainer = OnPrimaryContainerDark,
    secondary = SecondarySlateTeal,
    onSecondary = OnSecondaryWhite,
    secondaryContainer = SecondaryContainerLight,
    onSecondaryContainer = OnSecondaryContainerDark,
    tertiary = TertiaryClinicAmber,
    tertiaryContainer = TertiaryContainerWarm,
    onTertiaryContainer = OnTertiaryContainerDark,
    background = BackgroundSurfaceLight,
    onBackground = OnSurfaceInk,
    surface = SurfaceWhite,
    onSurface = OnSurfaceInk,
    surfaceVariant = SurfaceVariantSoft,
    onSurfaceVariant = OnSurfaceMuted,
    outline = OutlineSubtle,
    error = ErrorCrimson,
    errorContainer = ErrorContainerSoft,
    onErrorContainer = OnErrorContainerDark,
)

@Composable
fun GondarSmartQTheme(
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = LightColorScheme,
        typography = GondarTypography,
        shapes = GondarShapes,
        content = content,
    )
}
