import hashlib
import random
import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

# --- Page Configuration ---
st.set_page_config(
    page_title="Shubham Bank NetBanking Portal", page_icon="🏦", layout="centered"
)


# --- Database Setup & Helper Functions ---
def init_db():
    conn = sqlite3.connect("netbanking.db", check_same_thread=False)
    c = conn.cursor()
    # Users Table
    c.execute("""CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    password TEXT,
                    full_name TEXT,
                    account_no TEXT UNIQUE,
                    balance REAL
                )""")
    # Transactions Table
    c.execute("""CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_no TEXT,
                    date TEXT,
                    type TEXT,
                    bank TEXT,
                    recipient TEXT,
                    amount REAL,
                    balance_after REAL
                )""")
    conn.commit()
    return conn


conn = init_db()


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def generate_account_no():
    return str(random.randint(10000000000, 99999999999))


def create_user(username, password, full_name, initial_deposit):
    c = conn.cursor()
    acc_no = generate_account_no()
    try:
        c.execute(
            "INSERT INTO users VALUES (?, ?, ?, ?, ?)",
            (
                username,
                hash_password(password),
                full_name,
                acc_no,
                initial_deposit,
            ),
        )
        if initial_deposit > 0:
            log_transaction(
                acc_no,
                "Credit (Initial Deposit)",
                "Self Bank",
                "Self",
                initial_deposit,
                initial_deposit,
            )
        conn.commit()
        return True, acc_no
    except sqlite3.IntegrityError:
        return False, None


def authenticate_user(username, password):
    c = conn.cursor()
    c.execute(
        "SELECT * FROM users WHERE username=? AND password=?",
        (username, hash_password(password)),
    )
    return c.fetchone()


def get_user_data(username):
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=?", (username,))
    return c.fetchone()


def update_balance(username, new_balance):
    c = conn.cursor()
    c.execute(
        "UPDATE users SET balance=? WHERE username=?", (new_balance, username)
    )
    conn.commit()


def log_transaction(acc_no, tx_type, bank, recipient, amount, balance_after):
    c = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        """INSERT INTO transactions (account_no, date, type, bank, recipient, amount, balance_after) 
                 VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (acc_no, now, tx_type, bank, recipient, amount, balance_after),
    )
    conn.commit()


def get_transactions(acc_no):
    df = pd.read_sql_query(
        "SELECT date AS 'Date & Time', type AS 'Type', bank AS 'Bank', recipient AS 'Beneficiary/Ref', amount AS 'Amount (₹)', balance_after AS 'Closing Balance (₹)' FROM transactions WHERE account_no=? ORDER BY id DESC",
        conn,
        params=(acc_no,),
    )
    return df


# --- Session State Initialization ---
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.username = ""

# --- Main Application UI ---
st.title("🏦 Shubham Bank NetBanking Portal")

# ================= LOGGED OUT VIEW (LOGIN & REGISTER) =================
if not st.session_state.logged_in:
    tab1, tab2 = st.tabs(["🔐 Login", "📝 Create Account"])

    with tab1:
        st.subheader("Login to Your Account")
        with st.form("login_form"):
            login_user = st.text_input("Username")
            login_pass = st.text_input("Password", type="password")
            submit_login = st.form_submit_button("Login")

            if submit_login:
                user = authenticate_user(login_user, login_pass)
                if user:
                    st.session_state.logged_in = True
                    st.session_state.username = user[0]
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

    with tab2:
        st.subheader("Open a New Bank Account")
        with st.form("register_form"):
            new_name = st.text_input("Full Name")
            new_user = st.text_input("Choose Username")
            new_pass = st.text_input("Choose Password", type="password")
            init_dep = st.number_input(
                "Initial Deposit (₹)", min_value=500.0, value=1000.0, step=500.0
            )
            submit_reg = st.form_submit_button("Create Account")

            if submit_reg:
                if new_name and new_user and new_pass:
                    success, acc_no = create_user(
                        new_user, new_pass, new_name, init_dep
                    )
                    if success:
                        st.success(
                            f"Account created successfully! Your Account Number is **{acc_no}**. Please log in."
                        )
                    else:
                        st.error(
                            "Username already exists. Please choose another."
                        )
                else:
                    st.warning("Please fill in all fields.")

# ================= LOGGED IN VIEW (DASHBOARD) =================
else:
    user_data = get_user_data(st.session_state.username)
    username, _, full_name, account_no, balance = user_data

    # Sidebar Navigation & Account Summary
    with st.sidebar:
        st.header(f"Welcome, {full_name}")
        st.write(f"**A/C No:** `{account_no}`")
        st.metric(label="Available Balance", value=f"₹ {balance:,.2f}")
        st.divider()
        menu = st.radio(
            "Navigation",
            [
                "📊 Account Overview & Statement",
                "💸 Inter-Bank Fund Transfer",
                "💰 Deposit & Withdraw",
            ],
        )
        st.divider()
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.username = ""
            st.rerun()

    # --- SECTION 1: BANK STATEMENT ---
    if menu == "📊 Account Overview & Statement":
        st.subheader("Account Statement")
        col1, col2 = st.columns(2)
        col1.info(f"**Account Holder:** {full_name}")
        col2.info(f"**Account Number:** {account_no}")

        df_tx = get_transactions(account_no)
        if not df_tx.empty:
            st.dataframe(df_tx, use_container_width=True, hide_index=True)

            # Download Statement as CSV
            csv = df_tx.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="📥 Download Statement (CSV)",
                data=csv,
                file_name=f"statement_{account_no}.csv",
                mime="text/csv",
            )
        else:
            st.info("No transactions found for this account.")

    # --- SECTION 2: FUND TRANSFER ---
    elif menu == "💸 Inter-Bank Fund Transfer":
        st.subheader("Transfer Funds (NEFT / IMPS / RTGS)")

        banks = [
            "State Bank of India (SBI)",
            "HDFC Bank",
            "Tripura Gramin Bank (TGB)",
            "Punjab National Bank (PNB)",
            "ICICI Bank",
            "Axis Bank",
            "Bank of Baroda",
            "Canara Bank",
            "UCO Bank",
        ]

        with st.form("transfer_form"):
            target_bank = st.selectbox("Select Beneficiary Bank", banks)
            ben_name = st.text_input("Beneficiary Name")
            ben_acc = st.text_input("Beneficiary Account Number")
            ifsc_code = st.text_input("IFSC Code (e.g., SBIN0001234)")
            transfer_amt = st.number_input(
                "Amount to Transfer (₹)", min_value=1.0, step=100.0
            )
            remarks = st.text_input("Remarks (Optional)")
            submit_transfer = st.form_submit_button("Send Money")

            if submit_transfer:
                if not ben_name or not ben_acc or not ifsc_code:
                    st.warning("Please fill in all beneficiary details.")
                elif transfer_amt > balance:
                    st.error("Insufficient balance for this transfer.")
                else:
                    new_bal = balance - transfer_amt
                    update_balance(username, new_bal)
                    ref_info = f"{ben_name} (A/C: {ben_acc[-4:]})"
                    log_transaction(
                        account_no,
                        "Debit (Transfer)",
                        target_bank,
                        ref_info,
                        transfer_amt,
                        new_bal,
                    )
                    st.success(
                        f"Successfully transferred **₹{transfer_amt:,.2f}** to **{ben_name}** ({target_bank})!"
                    )
                    st.rerun()

    # --- SECTION 3: DEPOSIT & WITHDRAW ---
    elif menu == "💰 Deposit & Withdraw":
        st.subheader("Self Deposit & Withdrawal")

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("### ➕ Deposit Funds")
            with st.form("deposit_form"):
                dep_amt = st.number_input(
                    "Deposit Amount (₹)", min_value=10.0, step=100.0
                )
                dep_mode = st.selectbox(
                    "Deposit Mode",
                    ["UPI / NetBanking", "Cash Deposit Machine", "Cheque"],
                )
                submit_dep = st.form_submit_button("Deposit")

                if submit_dep:
                    new_bal = balance + dep_amt
