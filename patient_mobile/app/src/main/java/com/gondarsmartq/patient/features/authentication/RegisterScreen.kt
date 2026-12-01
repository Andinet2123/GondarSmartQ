package com.gondarsmartq.patient.features.authentication

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.ui.components.ErrorStateBox
import com.gondarsmartq.patient.core.ui.components.GondarTopBar

@Composable
fun RegisterScreen(
    onNavigateBackToLogin: () -> Unit,
    onRegistered: () -> Unit,
    viewModel: AuthViewModel = hiltViewModel(),
) {
    val state by viewModel.registerState.collectAsStateWithLifecycle()

    RegisterContent(
        state = state,
        onFullNameChange = viewModel::onRegisterFullNameChange,
        onPhoneChange = viewModel::onRegisterPhoneChange,
        onEmailChange = viewModel::onRegisterEmailChange,
        onPasswordChange = viewModel::onRegisterPasswordChange,
        onPasswordConfirmChange = viewModel::onRegisterPasswordConfirmChange,
        onTogglePasswordVisibility = viewModel::toggleRegisterPasswordVisibility,
        onSubmit = { viewModel.submitRegister(onRegistered) },
        onNavigateBackToLogin = onNavigateBackToLogin,
    )
}

@Composable
fun RegisterContent(
    state: RegisterUiState,
    onFullNameChange: (String) -> Unit,
    onPhoneChange: (String) -> Unit,
    onEmailChange: (String) -> Unit,
    onPasswordChange: (String) -> Unit,
    onPasswordConfirmChange: (String) -> Unit,
    onTogglePasswordVisibility: () -> Unit,
    onSubmit: () -> Unit,
    onNavigateBackToLogin: () -> Unit,
) {
    Scaffold(
        topBar = {
            GondarTopBar(
                title = "Create Patient Account",
                onNavigateBack = if (state.isLoading) null else onNavigateBackToLogin,
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "Register as a GondarSmartQ Patient",
                style = MaterialTheme.typography.headlineMedium,
            )
            Text(
                text = "Create your patient account using a valid Ethiopian phone number, optional email, and a password with at least 8 characters including a letter and a digit.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            if (state.submitError != null) {
                ErrorStateBox(
                    title = "Registration Error",
                    message = state.submitError,
                )
            }

            OutlinedTextField(
                value = state.fullName,
                onValueChange = onFullNameChange,
                enabled = !state.isLoading,
                label = { Text("Full Name *") },
                isError = state.fullNameError != null,
                supportingText = state.fullNameError?.let { msg -> { Text(msg) } },
                singleLine = true,
                keyboardOptions = KeyboardOptions(
                    capitalization = KeyboardCapitalization.Words,
                    imeAction = ImeAction.Next,
                ),
                modifier = Modifier.fillMaxWidth(),
                shape = MaterialTheme.shapes.medium,
            )

            OutlinedTextField(
                value = state.phoneNumber,
                onValueChange = onPhoneChange,
                enabled = !state.isLoading,
                label = { Text("Mobile Phone Number *") },
                placeholder = { Text("+251911223344 or 0911223344") },
                isError = state.phoneError != null,
                supportingText = state.phoneError?.let { msg -> { Text(msg) } },
                singleLine = true,
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Phone,
                    imeAction = ImeAction.Next,
                ),
                modifier = Modifier.fillMaxWidth(),
                shape = MaterialTheme.shapes.medium,
            )

            OutlinedTextField(
                value = state.email,
                onValueChange = onEmailChange,
                enabled = !state.isLoading,
                label = { Text("Email Address (Optional)") },
                isError = state.emailError != null,
                supportingText = state.emailError?.let { msg -> { Text(msg) } },
                singleLine = true,
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Email,
                    imeAction = ImeAction.Next,
                ),
                modifier = Modifier.fillMaxWidth(),
                shape = MaterialTheme.shapes.medium,
            )

            val visual = if (state.passwordVisible) {
                VisualTransformation.None
            } else {
                PasswordVisualTransformation()
            }

            OutlinedTextField(
                value = state.password,
                onValueChange = onPasswordChange,
                enabled = !state.isLoading,
                label = { Text("Password (8+ chars, letter & digit) *") },
                isError = state.passwordError != null,
                supportingText = state.passwordError?.let { msg -> { Text(msg) } },
                singleLine = true,
                visualTransformation = visual,
                trailingIcon = {
                    IconButton(onClick = onTogglePasswordVisibility) {
                        Icon(
                            imageVector = if (state.passwordVisible) {
                                Icons.Outlined.VisibilityOff
                            } else {
                                Icons.Outlined.Visibility
                            },
                            contentDescription = "Toggle password visibility",
                        )
                    }
                },
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Password,
                    imeAction = ImeAction.Next,
                ),
                modifier = Modifier.fillMaxWidth(),
                shape = MaterialTheme.shapes.medium,
            )

            OutlinedTextField(
                value = state.passwordConfirm,
                onValueChange = onPasswordConfirmChange,
                enabled = !state.isLoading,
                label = { Text("Confirm Password *") },
                isError = state.passwordConfirmError != null,
                supportingText = state.passwordConfirmError?.let { msg -> { Text(msg) } },
                singleLine = true,
                visualTransformation = visual,
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Password,
                    imeAction = ImeAction.Done,
                ),
                modifier = Modifier.fillMaxWidth(),
                shape = MaterialTheme.shapes.medium,
            )

            Button(
                onClick = onSubmit,
                enabled = !state.isLoading,
                modifier = Modifier
                    .fillMaxWidth()
                    .height(52.dp),
                shape = MaterialTheme.shapes.medium,
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                ),
            ) {
                if (state.isLoading) {
                    CircularProgressIndicator(
                        color = MaterialTheme.colorScheme.onPrimary,
                        modifier = Modifier.size(22.dp),
                        strokeWidth = 2.5.dp,
                    )
                } else {
                    Text(text = "Register Account", style = MaterialTheme.typography.labelLarge)
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Already have an account?",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                TextButton(
                    onClick = onNavigateBackToLogin,
                    enabled = !state.isLoading,
                ) {
                    Text("Sign In")
                }
            }
        }
    }
}
