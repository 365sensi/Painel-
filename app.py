from flask import Flask, render_template, request, redirect, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import re
from pathlib import Path

app = Flask(__name__)
app.secret_key = "365_secret_key_2026"

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database.db"
KEYS_PATH = BASE_DIR / "keys.txt"


def conectar():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def criar_banco():
    conn = conectar()

    conn.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT UNIQUE NOT NULL,
        senha_hash TEXT NOT NULL,
        key_usada TEXT UNIQUE NOT NULL,
        criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS access_keys (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key_code TEXT UNIQUE NOT NULL,
        usada INTEGER DEFAULT 0,
        usada_por TEXT,
        usada_em TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()


def importar_keys():

    if not KEYS_PATH.exists():
        print("keys.txt não encontrado.")
        return

    conn = conectar()

    with open(KEYS_PATH, "r", encoding="utf-8") as arquivo:
        keys = [linha.strip() for linha in arquivo if linha.strip()]

    conn.executemany(
        """
        INSERT OR IGNORE INTO access_keys
        (key_code, usada)
        VALUES (?, 0)
        """,
        [(key,) for key in keys]
    )

    conn.commit()
    conn.close()

    print(f"{len(keys)} keys carregadas.")


@app.route("/")
def index():

    if "usuario" in session:
        return redirect("/painel")

    return render_template("index.html")


@app.route("/cadastrar", methods=["POST"])
def cadastrar():

    key = request.form.get("key", "").strip()
    usuario = request.form.get("usuario", "").strip()
    senha = request.form.get("senha", "").strip()
    confirmar = request.form.get("confirmar", "").strip()

    if senha != confirmar:
        flash("As senhas não coincidem.", "erro")
        return redirect("/")

    if not re.match(r"^365-[A-Za-z0-9]{9}$", key):
        flash("Formato de key inválido.", "erro")
        return redirect("/")

    conn = conectar()

    key_db = conn.execute(
        "SELECT * FROM access_keys WHERE key_code=?",
        (key,)
    ).fetchone()

    if not key_db:
        conn.close()
        flash("Key inválida.", "erro")
        return redirect("/")

    if key_db["usada"] == 1:
        conn.close()
        flash("Essa key já foi utilizada.", "erro")
        return redirect("/")

    usuario_db = conn.execute(
        "SELECT * FROM users WHERE usuario=?",
        (usuario,)
    ).fetchone()

    if usuario_db:
        conn.close()
        flash("Usuário já existe.", "erro")
        return redirect("/")

    senha_hash = generate_password_hash(senha)

    conn.execute(
        """
        INSERT INTO users
        (usuario, senha_hash, key_usada)
        VALUES (?, ?, ?)
        """,
        (usuario, senha_hash, key)
    )

    conn.execute(
        """
        UPDATE access_keys
        SET usada = 1,
            usada_por = ?,
            usada_em = CURRENT_TIMESTAMP
        WHERE key_code = ?
        """,
        (usuario, key)
    )

    conn.commit()
    conn.close()

    flash("Conta criada com sucesso!", "sucesso")
    return redirect("/")


@app.route("/login", methods=["POST"])
def login():

    usuario = request.form.get("usuario", "").strip()
    senha = request.form.get("senha", "").strip()

    conn = conectar()

    conta = conn.execute(
        "SELECT * FROM users WHERE usuario=?",
        (usuario,)
    ).fetchone()

    conn.close()

    if conta is None:
        flash("Usuário não encontrado.", "erro")
        return redirect("/")

    if not check_password_hash(conta["senha_hash"], senha):
        flash("Senha incorreta.", "erro")
        return redirect("/")

    session["usuario"] = conta["usuario"]

    return redirect("/painel")


@app.route("/painel")
def painel():

    if "usuario" not in session:
        return redirect("/")

    return render_template(
        "painel.html",
        usuario=session["usuario"]
    )


@app.route("/sair")
def sair():

    session.clear()

    return redirect("/")


criar_banco()
importar_keys()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )