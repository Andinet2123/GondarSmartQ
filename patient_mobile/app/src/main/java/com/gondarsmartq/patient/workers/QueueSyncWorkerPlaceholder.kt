package com.gondarsmartq.patient.workers

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject

/**
 * WorkManager foundation prepared for Phase 4.4 background queue & notification reconciliation.
 * Currently performs no background network polling until patient authentication is integrated.
 */
@HiltWorker
class QueueSyncWorkerPlaceholder @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted workerParams: WorkerParameters,
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        return Result.success()
    }
}
