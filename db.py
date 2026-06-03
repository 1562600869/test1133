import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "climbing.db")
SCHEMA_VERSION = 2

VALID_LEVELS = ('V0', 'V1', 'V2', 'V3', 'V4', 'V5+')
VALID_MEMBER_STATUSES = ('active', 'paused')
VALID_ROUTE_STATUSES = ('open', 'closed', 'maintenance')


class ValidationError(Exception):
    pass


def validate_level(level):
    if level not in VALID_LEVELS:
        raise ValidationError(f"级别必须是 {VALID_LEVELS} 之一")


def validate_member_status(status):
    if status not in VALID_MEMBER_STATUSES:
        raise ValidationError(f"会员状态必须是 {VALID_MEMBER_STATUSES} 之一")


def validate_route_status(status):
    if status not in VALID_ROUTE_STATUSES:
        raise ValidationError(f"路线状态必须是 {VALID_ROUTE_STATUSES} 之一")


def validate_positive_int(n, field_name="数值"):
    try:
        i = int(n)
        if i < 1:
            raise ValueError()
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name}必须是正整数")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _get_version(conn):
    try:
        row = conn.execute("PRAGMA user_version").fetchone()
        return row[0] if row else 0
    except Exception:
        return 0


def _set_version(conn, v):
    conn.execute(f"PRAGMA user_version = {v}")


def init_db():
    conn = get_conn()
    current = _get_version(conn)
    c = conn.cursor()

    if current < 1:
        c.execute("""
            CREATE TABLE IF NOT EXISTS members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nickname TEXT NOT NULL,
                phone TEXT NOT NULL,
                level TEXT NOT NULL CHECK(level IN ('V0','V1','V2','V3','V4','V5+')),
                status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','paused')),
                created_at TEXT DEFAULT (datetime('now','localtime'))
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS routes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                route_code TEXT NOT NULL UNIQUE,
                difficulty TEXT NOT NULL CHECK(difficulty IN ('V0','V1','V2','V3','V4','V5+')),
                set_date TEXT NOT NULL,
                setter TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','closed','maintenance')),
                created_at TEXT DEFAULT (datetime('now','localtime'))
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS ascents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL,
                route_id INTEGER NOT NULL,
                ascent_date TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now','localtime')),
                FOREIGN KEY (member_id) REFERENCES members(id),
                FOREIGN KEY (route_id) REFERENCES routes(id),
                UNIQUE(member_id, route_id)
            )
        """)
        _set_version(conn, 1)

    if current < 2:
        try:
            c.execute("""
                CREATE TABLE IF NOT EXISTS ascents_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    member_id INTEGER NOT NULL,
                    route_id INTEGER NOT NULL,
                    ascent_date TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 1 CHECK(attempts >= 1),
                    created_at TEXT DEFAULT (datetime('now','localtime')),
                    FOREIGN KEY (member_id) REFERENCES members(id),
                    FOREIGN KEY (route_id) REFERENCES routes(id),
                    UNIQUE(member_id, route_id)
                )
            """)
            c.execute("INSERT INTO ascents_new SELECT * FROM ascents")
            c.execute("DROP TABLE ascents")
            c.execute("ALTER TABLE ascents_new RENAME TO ascents")
        except sqlite3.OperationalError:
            pass
        _set_version(conn, 2)

    conn.commit()
    conn.close()


def member_list():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM members ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def member_create(data):
    validate_level(data["level"])
    validate_member_status(data.get("status", "active"))
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO members (nickname, phone, level, status) VALUES (?,?,?,?)",
            (data["nickname"], data["phone"], data["level"], data.get("status", "active")),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def member_update(mid, data):
    validate_level(data["level"])
    validate_member_status(data["status"])
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE members SET nickname=?, phone=?, level=?, status=? WHERE id=?",
            (data["nickname"], data["phone"], data["level"], data["status"], mid),
        )
        conn.commit()
    finally:
        conn.close()


def member_delete(mid):
    conn = get_conn()
    try:
        conn.execute("DELETE FROM ascents WHERE member_id=?", (mid,))
        conn.execute("DELETE FROM members WHERE id=?", (mid,))
        conn.commit()
    finally:
        conn.close()


def route_list():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM routes ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def route_create(data):
    validate_level(data["difficulty"])
    validate_route_status(data.get("status", "open"))
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO routes (route_code, difficulty, set_date, setter, status) VALUES (?,?,?,?,?)",
            (data["route_code"], data["difficulty"], data["set_date"], data["setter"], data.get("status", "open")),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def route_update(rid, data):
    validate_level(data["difficulty"])
    validate_route_status(data["status"])
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE routes SET route_code=?, difficulty=?, set_date=?, setter=?, status=? WHERE id=?",
            (data["route_code"], data["difficulty"], data["set_date"], data["setter"], data["status"], rid),
        )
        conn.commit()
    finally:
        conn.close()


def route_delete(rid):
    conn = get_conn()
    try:
        conn.execute("DELETE FROM ascents WHERE route_id=?", (rid,))
        conn.execute("DELETE FROM routes WHERE id=?", (rid,))
        conn.commit()
    finally:
        conn.close()


def ascent_list():
    conn = get_conn()
    rows = conn.execute(
        """SELECT a.*, m.nickname, r.route_code, r.difficulty
           FROM ascents a
           JOIN members m ON a.member_id = m.id
           JOIN routes r ON a.route_id = r.id
           ORDER BY a.id DESC"""
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def ascent_create(data):
    validate_positive_int(data["attempts"], "尝试次数")
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO ascents (member_id, route_id, ascent_date, attempts) VALUES (?,?,?,?)",
            (data["member_id"], data["route_id"], data["ascent_date"], data["attempts"]),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError as e:
        if "UNIQUE" in str(e):
            raise ValidationError("该会员已完成过此路线，同一会员同一路线只能有一条完攀记录")
        raise
    finally:
        conn.close()


def ascent_delete(aid):
    conn = get_conn()
    try:
        conn.execute("DELETE FROM ascents WHERE id=?", (aid,))
        conn.commit()
    finally:
        conn.close()


def stats_route(rid):
    conn = get_conn()
    row = conn.execute(
        """SELECT COUNT(*) as climber_count,
                  ROUND(AVG(attempts),1) as avg_attempts
           FROM ascents WHERE route_id=?""",
        (rid,),
    ).fetchone()
    conn.close()
    return dict(row) if row else {"climber_count": 0, "avg_attempts": 0}


def stats_member(mid):
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) as total FROM ascents WHERE member_id=?", (mid,)).fetchone()
    dist = conn.execute(
        """SELECT r.difficulty, COUNT(*) as count
           FROM ascents a JOIN routes r ON a.route_id = r.id
           WHERE a.member_id=? GROUP BY r.difficulty""",
        (mid,),
    ).fetchall()
    conn.close()
    return {
        "total": total["total"] if total else 0,
        "distribution": [dict(r) for r in dist],
    }


def stats_monthly():
    conn = get_conn()
    row = conn.execute(
        """SELECT COUNT(*) as count
           FROM ascents
           WHERE strftime('%Y-%m', ascent_date) = strftime('%Y-%m', 'now', 'localtime')"""
    ).fetchone()
    conn.close()
    return {"monthly_count": row["count"] if row else 0}
