"""Use real embeddings in a session-local PostgreSQL TEMP table, then rollback."""

import os
import time

import psycopg

from validation_common import OUT, config, cosine, read_json, save


def main():
    config()  # Loads existing .env without changing it.
    data = read_json(OUT / "similarity_vectors.json")
    vectors = [(receipt, values["combined"]) for receipt, values in data["vectors"].items()]
    dimensions = len(vectors[0][1])
    if any(len(v) != dimensions for _, v in vectors):
        raise ValueError("Mixed embedding dimensions")
    inputs = {r["rcept_no"]: r for r in read_json(OUT / "similarity_inputs.json")}
    result = {"model": data["model"], "dimensions": dimensions,
              "isolation": "TEMP TABLE ON COMMIT DROP plus explicit rollback",
              "service_tables_changed": False}
    connection = psycopg.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"), port=os.getenv("DB_PORT", "5432"),
        dbname=os.environ["DB_NAME"], user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"], connect_timeout=5,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL statement_timeout = '10s'")
            cursor.execute("SELECT extversion FROM pg_extension WHERE extname='vector'")
            result["extension_version"] = cursor.fetchone()[0]
            # Dimension is a checked integer, never an external SQL fragment.
            cursor.execute(
                f"CREATE TEMP TABLE ai_validation_vectors (receipt text, "
                f"company text, fiscal_year int, filed_at text, embedding vector({dimensions})) "
                "ON COMMIT DROP"
            )
            for receipt, vector in vectors:
                row = inputs[receipt]
                cursor.execute(
                    "INSERT INTO ai_validation_vectors VALUES (%s,%s,%s,%s,%s::vector)",
                    (receipt, row["company"], row["year"], row["rcept_dt"], str(vector)),
                )
            receipt, query = vectors[0]
            start = time.perf_counter()
            cursor.execute(
                "SELECT receipt, 1-(embedding <=> %s::vector) AS similarity "
                "FROM ai_validation_vectors ORDER BY embedding <=> %s::vector, receipt LIMIT 5",
                (str(query), str(query)),
            )
            found = cursor.fetchall()
            result["query_seconds"] = round(time.perf_counter()-start, 6)
            result["top5"] = [{"rcept_no": r, "cosine": score} for r, score in found]
            lookup = dict(vectors)
            result["max_python_sql_cosine_difference"] = max(
                abs(cosine(query, lookup[r])-score) for r, score in found
            )
            cursor.execute(
                "SELECT receipt FROM ai_validation_vectors WHERE company=%s "
                "AND fiscal_year=%s AND filed_at<=%s",
                (inputs[receipt]["company"], inputs[receipt]["year"], "20261207"),
            )
            result["metadata_filter_matches"] = [r[0] for r in cursor.fetchall()]
        connection.rollback()
        with connection.cursor() as cursor:
            cursor.execute("SELECT to_regclass('pg_temp.ai_validation_vectors')")
            result["temp_table_absent_after_rollback"] = cursor.fetchone()[0] is None
        result["status"] = "success"
    finally:
        connection.rollback()
        connection.close()
    save(OUT / "pgvector_result.json", result)
    print("Actual embedding TEMP-table insertion, cosine and filter checks complete.")


if __name__ == "__main__":
    main()
