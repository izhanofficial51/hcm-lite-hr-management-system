import streamlit as st
import sqlite3, hashlib, os
from datetime import date, datetime
from pathlib import Path

DB = Path(__file__).with_name("hcm_lite.db")

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def hash_pw(p):
    return hashlib.sha256(p.encode()).hexdigest()

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT, employee_id INTEGER);
        CREATE TABLE IF NOT EXISTS employees(id INTEGER PRIMARY KEY, code TEXT UNIQUE, name TEXT, email TEXT, department TEXT, designation TEXT, salary REAL, phone TEXT, active INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY, employee_id INTEGER, day TEXT, check_in TEXT, check_out TEXT, status TEXT, UNIQUE(employee_id,day));
        CREATE TABLE IF NOT EXISTS leaves(id INTEGER PRIMARY KEY, employee_id INTEGER, leave_type TEXT, start_date TEXT, end_date TEXT, reason TEXT, status TEXT DEFAULT 'Pending', comment TEXT);
        CREATE TABLE IF NOT EXISTS payroll(id INTEGER PRIMARY KEY, employee_id INTEGER, month TEXT, basic REAL, gross REAL, deduction REAL, net REAL, UNIQUE(employee_id,month));
        CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY, title TEXT, body TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, actor TEXT, action TEXT, details TEXT, created_at TEXT);
        """)
        if not c.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            c.execute("INSERT INTO users(username,password,role) VALUES(?,?,?)",
                      ("admin", hash_pw("admin123"), "Admin"))
        c.commit()

def log(action, details):
    with db() as c:
        c.execute("INSERT INTO audit(actor,action,details,created_at) VALUES(?,?,?,?)",
                  (st.session_state.user["username"], action, details, datetime.now().isoformat(timespec="seconds")))

def rows(sql, args=()):
    with db() as c:
        return c.execute(sql, args).fetchall()

def run(sql, args=()):
    with db() as c:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid

def login():
    st.title("HCM Lite")
    st.caption("AI-assisted Human Capital Management")
    with st.form("login"):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        ok = st.form_submit_button("Sign in", use_container_width=True)
    if ok:
        user = rows("SELECT * FROM users WHERE username=? AND password=?", (u.strip(), hash_pw(p)))
        if user:
            st.session_state.user = dict(user[0])
            st.rerun()
        else:
            st.error("Invalid username or password.")
    st.info("First login: username **admin**, password **admin123**. Change this password after login.")

def main():
    init_db()
    if "user" not in st.session_state:
        login()
        return

    user = st.session_state.user
    role = user["role"]
    st.sidebar.title("HCM Lite")
    st.sidebar.write(f"Signed in: **{user['username']}**")
    st.sidebar.caption(f"Role: {role}")
    if st.sidebar.button("Log out"):
        del st.session_state.user
        st.rerun()

    menu = ["Dashboard", "My Profile", "AI Assistant", "Announcements"]
    if role in ("Admin", "HR"):
        menu += ["Employees", "Attendance", "Leave Requests", "Payroll"]
    if role == "Admin":
        menu += ["User Accounts", "Audit Log", "Organization Setup"]
    page = st.sidebar.radio("Navigation", menu)

    if page == "Dashboard": dashboard(user)
    elif page == "My Profile": profile(user)
    elif page == "Employees": employees_page()
    elif page == "Attendance": attendance_page(user)
    elif page == "Leave Requests": leave_page(user)
    elif page == "Payroll": payroll_page(user)
    elif page == "User Accounts": users_page()
    elif page == "Audit Log": audit_page()
    elif page == "Organization Setup": setup_page()
    elif page == "Announcements": announcements_page(user)
    elif page == "AI Assistant": assistant(user)

def employee_for_user(user):
    if user.get("employee_id"):
        found = rows("SELECT * FROM employees WHERE id=?", (user["employee_id"],))
        return found[0] if found else None
    return None

def dashboard(user):
    st.title("Dashboard")
    emp_count = rows("SELECT COUNT(*) n FROM employees WHERE active=1")[0]["n"]
    today = date.today().isoformat()
    present = rows("SELECT COUNT(*) n FROM attendance WHERE day=? AND status IN ('Present','Late')", (today,))[0]["n"]
    on_leave = rows("SELECT COUNT(*) n FROM leaves WHERE status='Approved' AND start_date<=? AND end_date>=?", (today,today))[0]["n"]
    a,b,c = st.columns(3)
    a.metric("Active employees", emp_count)
    b.metric("Present today", present)
    c.metric("On leave today", on_leave)
    st.subheader("Recent announcements")
    for x in rows("SELECT * FROM announcements ORDER BY id DESC LIMIT 5"):
        st.write("**"+x["title"]+"**")
        st.write(x["body"])
        st.caption(x["created_at"])
    st.subheader("Attendance overview")
    data = rows("SELECT status, COUNT(*) n FROM attendance WHERE day=? GROUP BY status",(today,))
    if data:
        st.bar_chart({x["status"]:x["n"] for x in data})
    else:
        st.info("No attendance has been recorded today.")

def profile(user):
    st.title("My Profile")
    emp = employee_for_user(user)
    if not emp:
        st.info("Your login is not linked to an employee record. Ask HR to link it.")
        return
    for k in ["code","name","email","department","designation","phone"]:
        st.write(f"**{k.title()}:** {emp[k]}")
    st.write(f"**Salary:** PKR {emp['salary']:,.0f}")
    st.subheader("My attendance")
    for x in rows("SELECT * FROM attendance WHERE employee_id=? ORDER BY day DESC LIMIT 10",(emp["id"],)):
        st.write(f"{x['day']} — {x['status']} — In: {x['check_in'] or '-'} — Out: {x['check_out'] or '-'}")
    st.subheader("My leave requests")
    for x in rows("SELECT * FROM leaves WHERE employee_id=? ORDER BY id DESC",(emp["id"],)):
        st.write(f"{x['leave_type']} | {x['start_date']} to {x['end_date']} | {x['status']}")

def employees_page():
    st.title("Employee Management")
    with st.form("add_emp"):
        st.subheader("Register employee")
        code=st.text_input("Employee code")
        name=st.text_input("Full name")
        email=st.text_input("Email")
        dept=st.text_input("Department")
        designation=st.text_input("Designation")
        salary=st.number_input("Monthly basic salary (PKR)", min_value=0.0, step=1000.0)
        phone=st.text_input("Phone")
        submit=st.form_submit_button("Save employee")
    if submit:
        if not code or not name:
            st.error("Employee code and name are required.")
        else:
            try:
                eid=run("INSERT INTO employees(code,name,email,department,designation,salary,phone) VALUES(?,?,?,?,?,?,?)",
                        (code,name,email,dept,designation,salary,phone))
                log("Employee created", f"{code} - {name}")
                st.success(f"Employee saved. Employee ID: {eid}")
            except sqlite3.IntegrityError:
                st.error("Employee code already exists.")
    st.subheader("Employee directory")
    search=st.text_input("Search by name, code or department")
    data=rows("SELECT * FROM employees WHERE name LIKE ? OR code LIKE ? OR department LIKE ? ORDER BY id DESC",
              (f"%{search}%",)*3)
    if data:
        st.dataframe([dict(x) for x in data], use_container_width=True)
    else: st.info("No employees found.")

def attendance_page(user):
    st.title("Attendance")
    if user["role"] == "Employee":
        emp=employee_for_user(user)
        if not emp:
            st.warning("Your account is not linked to an employee.")
            return
        selected_id=emp["id"]
    else:
        employees=rows("SELECT id,name,code FROM employees WHERE active=1 ORDER BY name")
        if not employees:
            st.info("Register employees first."); return
        opts={f"{x['name']} ({x['code']})":x["id"] for x in employees}
        selected_id=opts[st.selectbox("Select employee",list(opts))]
    today=date.today().isoformat()
    existing=rows("SELECT * FROM attendance WHERE employee_id=? AND day=?",(selected_id,today))
    if not existing:
        if st.button("Check in"):
            now=datetime.now()
            status="Late" if now.hour>9 or (now.hour==9 and now.minute>15) else "Present"
            run("INSERT INTO attendance(employee_id,day,check_in,status) VALUES(?,?,?,?)",
                (selected_id,today,now.strftime("%H:%M:%S"),status))
            log("Check in",f"Employee {selected_id}")
            st.success("Check-in saved."); st.rerun()
    else:
        x=existing[0]
        st.write(f"Check-in: {x['check_in']} | Status: {x['status']}")
        if not x["check_out"] and st.button("Check out"):
            run("UPDATE attendance SET check_out=? WHERE id=?",
                (datetime.now().strftime("%H:%M:%S"),x["id"]))
            log("Check out",f"Employee {selected_id}")
            st.success("Check-out saved."); st.rerun()
        elif x["check_out"]:
            st.success(f"Checked out at {x['check_out']}")
    st.subheader("Attendance records")
    if user["role"] == "Employee":
        data=rows("SELECT * FROM attendance WHERE employee_id=? ORDER BY day DESC LIMIT 30",(selected_id,))
    else:
        data=rows("SELECT a.*,e.name,e.code FROM attendance a JOIN employees e ON e.id=a.employee_id ORDER BY day DESC LIMIT 100")
    st.dataframe([dict(x) for x in data], use_container_width=True)

def leave_page(user):
    st.title("Leave Management")
    if user["role"] == "Employee":
        emp=employee_for_user(user)
        if not emp: st.warning("Your account is not linked to an employee."); return
        eid=emp["id"]
        with st.form("leave"):
            typ=st.selectbox("Leave type",["Annual","Sick","Casual","Unpaid"])
            start=st.date_input("Start date")
            end=st.date_input("End date")
            reason=st.text_area("Reason")
            submit=st.form_submit_button("Submit request")
        if submit:
            if end < start: st.error("End date cannot be before start date.")
            else:
                run("INSERT INTO leaves(employee_id,leave_type,start_date,end_date,reason) VALUES(?,?,?,?,?)",
                    (eid,typ,start.isoformat(),end.isoformat(),reason))
                log("Leave requested",f"{typ}: {start} to {end}")
                st.success("Leave request submitted.")
        data=rows("SELECT * FROM leaves WHERE employee_id=? ORDER BY id DESC",(eid,))
    else:
        data=rows("SELECT l.*,e.name,e.code FROM leaves l JOIN employees e ON e.id=l.employee_id ORDER BY l.id DESC")
        for x in data:
            if x["status"]=="Pending":
                with st.expander(f"{x['name']} — {x['leave_type']} — {x['start_date']} to {x['end_date']}"):
                    st.write(x["reason"])
                    comment=st.text_input("Comment",key=f"c{x['id']}")
                    c1,c2=st.columns(2)
                    if c1.button("Approve",key=f"a{x['id']}"):
                        run("UPDATE leaves SET status='Approved',comment=? WHERE id=?",(comment,x["id"]))
                        log("Leave approved",str(x["id"])); st.rerun()
                    if c2.button("Reject",key=f"r{x['id']}"):
                        run("UPDATE leaves SET status='Rejected',comment=? WHERE id=?",(comment,x["id"]))
                        log("Leave rejected",str(x["id"])); st.rerun()
    st.subheader("Leave history")
    st.dataframe([dict(x) for x in data], use_container_width=True)

def payroll_page(user):
    st.title("Payroll Lite")
    if user["role"]=="Employee":
        emp=employee_for_user(user)
        if not emp: st.warning("Account not linked."); return
        data=rows("SELECT * FROM payroll WHERE employee_id=? ORDER BY month DESC",(emp["id"],))
        st.dataframe([dict(x) for x in data],use_container_width=True)
        return
    emps=rows("SELECT * FROM employees WHERE active=1")
    if not emps: st.info("Register employees first."); return
    month=st.text_input("Payroll month (YYYY-MM)",date.today().strftime("%Y-%m"))
    if st.button("Generate payroll"):
        for e in emps:
            basic=float(e["salary"])
            gross=basic*1.5
            deduction=0.0
            try:
                run("INSERT OR IGNORE INTO payroll(employee_id,month,basic,gross,deduction,net) VALUES(?,?,?,?,?,?)",
                    (e["id"],month,basic,gross,deduction,gross-deduction))
            except Exception: pass
        log("Payroll generated",month)
        st.success("Payroll draft generated.")
    data=rows("SELECT p.*,e.name,e.code FROM payroll p JOIN employees e ON e.id=p.employee_id WHERE month=?",(month,))
    st.dataframe([dict(x) for x in data],use_container_width=True)
    if data:
        st.download_button("Download payroll CSV",
            "Employee,Code,Month,Basic,Gross,Deduction,Net\n"+"\n".join(
            f"{x['name']},{x['code']},{x['month']},{x['basic']},{x['gross']},{x['deduction']},{x['net']}" for x in data),
            file_name=f"payroll_{month}.csv",mime="text/csv")

def users_page():
    st.title("User Accounts")
    with st.form("new_user"):
        username=st.text_input("Username")
        password=st.text_input("Temporary password",type="password")
        role=st.selectbox("Role",["Admin","HR","Employee"])
        emps=rows("SELECT id,name,code FROM employees ORDER BY name")
        mapping={"Not linked":None}
        mapping.update({f"{e['name']} ({e['code']})":e["id"] for e in emps})
        link=st.selectbox("Link employee (for Employee role)",list(mapping))
        submit=st.form_submit_button("Create account")
    if submit:
        try:
            run("INSERT INTO users(username,password,role,employee_id) VALUES(?,?,?,?)",
                (username,hash_pw(password),role,mapping[link]))
            log("User created",f"{username} ({role})")
            st.success("Account created.")
        except sqlite3.IntegrityError: st.error("Username already exists.")
    st.dataframe([dict(x) for x in rows("SELECT id,username,role,employee_id FROM users")],use_container_width=True)

def audit_page():
    st.title("Audit Log")
    st.dataframe([dict(x) for x in rows("SELECT * FROM audit ORDER BY id DESC LIMIT 200")],use_container_width=True)

def setup_page():
    st.title("Organization Setup")
    st.info("Configure your company basics here. This starter stores employee departments and salary records in the local SQLite database.")
    with st.form("org"):
        company=st.text_input("Company name", "My Company")
        start=st.time_input("Office start time")
        grace=st.number_input("Grace period (minutes)",0,120,15)
        submit=st.form_submit_button("Save settings")
    if submit:
        run("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY,value TEXT)")
        for k,v in [("company",company),("office_start",str(start)),("grace_minutes",str(grace))]:
            run("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",(k,v))
        log("Organization settings updated",company)
        st.success("Settings saved.")

def announcements_page(user):
    st.title("Announcements")
    if user["role"] in ("Admin","HR"):
        with st.form("announce"):
            title=st.text_input("Title")
            body=st.text_area("Message")
            submit=st.form_submit_button("Publish")
        if submit and title and body:
            run("INSERT INTO announcements(title,body,created_at) VALUES(?,?,?)",
                (title,body,datetime.now().isoformat(timespec="seconds")))
            log("Announcement published",title); st.success("Published."); st.rerun()
    for x in rows("SELECT * FROM announcements ORDER BY id DESC"):
        st.subheader(x["title"]); st.write(x["body"]); st.caption(x["created_at"])

def assistant(user):
    st.title("HCM Lite AI Assistant")
    st.caption("Demo assistant: answers basic questions using current app records. Connect an LLM API for full natural-language AI.")
    q=st.text_input("Ask about employees, attendance, leave or policy")
    if st.button("Ask") and q:
        low=q.lower()
        today=date.today().isoformat()
        if "employee" in low or "headcount" in low:
            n=rows("SELECT COUNT(*) n FROM employees WHERE active=1")[0]["n"]
            answer=f"There are {n} active employees."
        elif "present" in low or "attendance" in low:
            n=rows("SELECT COUNT(*) n FROM attendance WHERE day=? AND status IN ('Present','Late')",(today,))[0]["n"]
            answer=f"{n} employees have checked in today."
        elif "leave" in low:
            n=rows("SELECT COUNT(*) n FROM leaves WHERE status='Approved' AND start_date<=? AND end_date>=?",(today,today))[0]["n"]
            answer=f"{n} approved leave records cover today."
        elif "salary" in low:
            answer="For privacy, employee salary details are not disclosed through this demo assistant."
        else:
            answer="I can currently answer basic questions about headcount, attendance, leave and salary privacy. Please ask one of these."
        st.success(answer)

if __name__ == "__main__":
    main()
