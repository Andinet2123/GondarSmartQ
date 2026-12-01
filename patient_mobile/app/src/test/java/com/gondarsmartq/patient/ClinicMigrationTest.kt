package com.gondarsmartq.patient

import androidx.sqlite.db.SupportSQLiteDatabase
import com.gondarsmartq.patient.core.database.DatabaseMigrations
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.lang.reflect.Proxy
import java.util.Locale

class ClinicMigrationTest {

    @Test
    fun `MIGRATION_1_2 alters cached_facilities non-destructively and adds department and service tables`() {
        assertEquals(1, DatabaseMigrations.MIGRATION_1_2.startVersion)
        assertEquals(2, DatabaseMigrations.MIGRATION_1_2.endVersion)

        val executedSql = mutableListOf<String>()
        val dbProxy = Proxy.newProxyInstance(
            SupportSQLiteDatabase::class.java.classLoader,
            arrayOf(SupportSQLiteDatabase::class.java),
        ) { _, method, args ->
            if (method.name == "execSQL" && args != null && args.isNotEmpty()) {
                executedSql.add(args[0] as String)
            }
            null
        } as SupportSQLiteDatabase

        DatabaseMigrations.MIGRATION_1_2.migrate(dbProxy)

        val joined = executedSql.joinToString("\n")
        assertTrue(joined.contains("ALTER TABLE `cached_facilities` ADD COLUMN `createdAt`"))
        assertTrue(joined.contains("ALTER TABLE `cached_facilities` ADD COLUMN `updatedAt`"))
        assertTrue(joined.contains("CREATE TABLE IF NOT EXISTS `cached_departments`"))
        assertTrue(joined.contains("CREATE TABLE IF NOT EXISTS `cached_services`"))
        // Must never drop tables or touch unrelated cached_queue_snapshots
        assertTrue(!joined.uppercase(Locale.US).contains("DROP TABLE"))
        assertTrue(!joined.contains("cached_queue_snapshots"))
    }
}
