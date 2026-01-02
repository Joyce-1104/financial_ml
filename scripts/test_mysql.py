import pymysql

try:
    conn = pymysql.connect(
        host="localhost",
        user="root",
        password="Joyce@0411"
    )
    print("Connected successfully!")

    with conn.cursor() as cur:
        cur.execute("SHOW DATABASES;")
        print("Databases on THIS server:")
        for db in cur.fetchall():
            print(db)

except Exception as e:
    print("Error:", e)
