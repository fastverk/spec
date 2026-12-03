// Export from a read-only snapshot after stopping Neon writers. Keep stdout
// in a private file because both logs carry reviewer identifiers.
import pg from "pg";

const connectionString = process.env.DATABASE_URL;
if (!connectionString) throw new Error("DATABASE_URL must name a Neon read-only connection");

const db = new pg.Client({ connectionString });
const literal = (value) => `CAST(X'${Buffer.from(value, "utf8").toString("hex")}' AS TEXT)`;
const tables = ["proposal_log", "evaluation_log"];

try {
  await db.connect();
  await db.query("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY");
  for (const table of tables) {
    const { rows } = await db.query(
      `SELECT seq::text, written_at::text, line FROM spec.${table} ORDER BY seq`,
    );
    for (const row of rows) {
      if (!/^[1-9][0-9]*$/.test(row.seq)) throw new Error("Invalid log sequence");
      process.stdout.write(
        `INSERT INTO ${table}(seq,written_at,line) VALUES (${row.seq},${literal(row.written_at)},${literal(row.line)});\n`,
      );
    }
    process.stderr.write(`${table}: ${rows.length} records\n`);
  }
  await db.query("COMMIT");
} finally {
  await db.end();
}
