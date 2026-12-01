package com.gondarsmartq.patient.core.database

import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

/**
 * Non-destructive Room schema migrations preserving existing cached records.
 */
object DatabaseMigrations {

    val MIGRATION_1_2: Migration = object : Migration(1, 2) {
        override fun migrate(db: SupportSQLiteDatabase) {
            db.execSQL(
                "ALTER TABLE `cached_facilities` ADD COLUMN `createdAt` TEXT NOT NULL DEFAULT ''",
            )
            db.execSQL(
                "ALTER TABLE `cached_facilities` ADD COLUMN `updatedAt` TEXT NOT NULL DEFAULT ''",
            )
            db.execSQL(
                """
                CREATE TABLE IF NOT EXISTS `cached_departments` (
                    `id` TEXT NOT NULL,
                    `facilityId` TEXT NOT NULL,
                    `departmentName` TEXT NOT NULL,
                    `description` TEXT,
                    `isActive` INTEGER NOT NULL,
                    `createdAt` TEXT NOT NULL,
                    `updatedAt` TEXT NOT NULL,
                    `cachedAtEpochMs` INTEGER NOT NULL,
                    PRIMARY KEY(`id`)
                )
                """.trimIndent(),
            )
            db.execSQL(
                """
                CREATE TABLE IF NOT EXISTS `cached_services` (
                    `id` TEXT NOT NULL,
                    `departmentId` TEXT NOT NULL,
                    `serviceName` TEXT NOT NULL,
                    `serviceType` TEXT NOT NULL,
                    `averageConsultationMinutes` REAL NOT NULL,
                    `isActive` INTEGER NOT NULL,
                    `createdAt` TEXT NOT NULL,
                    `updatedAt` TEXT NOT NULL,
                    `cachedAtEpochMs` INTEGER NOT NULL,
                    PRIMARY KEY(`id`)
                )
                """.trimIndent(),
            )
        }
    }
}
