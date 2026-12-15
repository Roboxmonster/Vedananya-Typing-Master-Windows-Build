import os, sys, sqlite3, tkinter as tk, random, time, threading, json, socket, hashlib, secrets, csv, urllib.request, urllib.error
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from tkinter import ttk, messagebox, filedialog, simpledialog
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote

APP = "Vedananya Typing Master"
NAVY, BLUE, ORANGE = "#12477C", "#1769AA", "#F28C00"
PALE, INK, GREEN, RED = "#F3F7FC", "#17324D", "#21966B", "#D94B4B"
LANGUAGES = {
 "English": [
  ("Beginner","Home Row","A good student learns every day. Practice makes our typing fast and accurate. Sit straight and keep your fingers on the home row."),
  ("Intermediate","Computer Skills","Computers help us learn, create documents, solve problems and communicate with people. Regular practice improves speed and accuracy."),
  ("Advanced","Digital Literacy","Digital literacy is an essential skill in modern education and employment. Consistent practice, attention to detail and effective time management lead to improvement.")
 ],
 "Bengali": [
  ("Beginner","সহজ অনুচ্ছেদ","আমি প্রতিদিন নতুন কিছু শিখি। কম্পিউটার আমাদের পড়াশোনা, কাজ এবং যোগাযোগ করতে সাহায্য করে। নিয়মিত অনুশীলন করলে টাইপিংয়ের গতি ও নির্ভুলতা বাড়ে।"),
  ("Intermediate","কম্পিউটার শিক্ষা","কম্পিউটার শিক্ষার মাধ্যমে আমরা বিভিন্ন ডিজিটাল কাজ করতে পারি। সঠিকভাবে টাইপ করা একটি গুরুত্বপূর্ণ দক্ষতা। ধৈর্য ও নিয়মিত অনুশীলন সাফল্যের চাবিকাঠি।")
 ],
 "Hindi": [
  ("Beginner","सरल अनुच्छेद","मैं हर दिन कुछ नया सीखता हूँ। कंप्यूटर पढ़ाई, काम और संचार में हमारी मदद करता है। नियमित अभ्यास से टाइपिंग की गति और शुद्धता बढ़ती है।"),
  ("Intermediate","कंप्यूटर शिक्षा","कंप्यूटर शिक्षा आज के समय में बहुत उपयोगी है। सही तरीके से टाइप करना एक महत्वपूर्ण कौशल है। धैर्य और नियमित अभ्यास से अच्छा परिणाम मिलता है।")
 ]
}
WORDS = ["APPLE","TIGER","ROCKET","SCHOOL","FLOWER","PLANET","RABBIT","PENCIL","RAINBOW","MONKEY","FRIEND","COMPUTER","BUTTERFLY","ORANGE","GARDEN"]

def appdata():
    p=os.path.join(os.environ.get("LOCALAPPDATA",os.path.expanduser("~")),"VedananyaTypingMaster")
    os.makedirs(p,exist_ok=True); return p
DB=os.path.join(appdata(),"typing_master.db")
def resource(p):
    root=getattr(sys,"_MEIPASS",os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root,p)
def db():
    c=sqlite3.connect(DB,check_same_thread=False)
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY, code TEXT UNIQUE, name TEXT NOT NULL, batch TEXT DEFAULT '', created TEXT);
    CREATE TABLE IF NOT EXISTS passages(id INTEGER PRIMARY KEY, language TEXT, level TEXT, title TEXT, body TEXT);
    CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY, code TEXT, name TEXT, mode TEXT, language TEXT, duration INTEGER, wpm REAL, accuracy REAL, correct INTEGER, errors INTEGER, typed INTEGER, created TEXT);
    CREATE TABLE IF NOT EXISTS exams(id INTEGER PRIMARY KEY, title TEXT, language TEXT, duration INTEGER, passage TEXT, pin TEXT, active INTEGER DEFAULT 0, created TEXT);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    """)
    if not c.execute("SELECT 1 FROM settings WHERE key='admin_hash'").fetchone():
        c.execute("INSERT INTO settings VALUES('admin_hash',?)",(hashlib.sha256(b"veda1234").hexdigest(),))
    if not c.execute("SELECT 1 FROM passages LIMIT 1").fetchone():
        for lang, items in LANGUAGES.items():
            for level,title,body in items: c.execute("INSERT INTO passages(language,level,title,body) VALUES(?,?,?,?)",(lang,level,title,body))
    c.commit(); return c

def get_ip():
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try: s.connect(("8.8.8.8",80)); ip=s.getsockname()[0]
    except Exception: ip="127.0.0.1"
    finally:s.close()
    return ip

class LANHost:
    """Small classroom LAN API. The host PC keeps the authoritative exam/results."""
    def __init__(self, app, port=8765):
        self.app=app; self.port=port; self.server=None; self.thread=None
    def start(self):
        app=self.app
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def sendj(self,code,obj):
                data=json.dumps(obj,ensure_ascii=False).encode("utf-8")
                self.send_response(code); self.send_header("Content-Type","application/json; charset=utf-8")
                self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
            def do_GET(self):
                if urlparse(self.path).path!="/exam": return self.sendj(404,{"error":"not found"})
                row=app.con.execute("SELECT title,language,duration,passage,pin FROM exams WHERE active=1 ORDER BY id DESC LIMIT 1").fetchone()
                if not row:return self.sendj(404,{"error":"No active examination"})
                supplied=parse_qs(urlparse(self.path).query).get("pin",[""])[0]
                if not secrets.compare_digest(str(supplied),str(row[4])):return self.sendj(403,{"error":"Invalid exam PIN"})
                self.sendj(200,{"title":row[0],"language":row[1],"duration":row[2],"passage":row[3]})
            def do_POST(self):
                if self.path!="/result":return self.sendj(404,{"error":"not found"})
                try:
                    n=int(self.headers.get("Content-Length","0"))
                    if n>100000:return self.sendj(413,{"error":"too large"})
                    d=json.loads(self.rfile.read(n).decode("utf-8"))
                    row=app.con.execute("SELECT pin FROM exams WHERE active=1 ORDER BY id DESC LIMIT 1").fetchone()
                    if not row or d.get("pin")!=row[0]:return self.sendj(403,{"error":"Invalid exam PIN"})
                    app.save_result(d.get("code",""),d.get("name","LAN Student"),"LAN Exam",d.get("language","English"),int(d.get("duration",60)),float(d.get("wpm",0)),float(d.get("accuracy",0)),int(d.get("correct",0)),int(d.get("errors",0)),int(d.get("typed",0)))
                    self.sendj(200,{"ok":True})
                except Exception as e:self.sendj(400,{"error":str(e)})
        self.server=ThreadingHTTPServer(("0.0.0.0",self.port),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
    def stop(self):
        if self.server:self.server.shutdown(); self.server.server_close(); self.server=None

class App:
 def __init__(self,root):
    self.root=root; self.con=db(); self.code=""; self.name="Guest"; self.lang="English"; self.active=False
    self.host=LANHost(self); self.root.title(APP); self.root.geometry("1160x790"); self.root.minsize(920,660); self.root.configure(bg=PALE)
    try:self.root.iconbitmap(resource("assets/vedananya_app_icon.ico"))
    except:pass
    self.shell(); self.home()
 def shell(self):
    h=tk.Frame(self.root,bg=NAVY,height=88); h.pack(fill="x"); h.pack_propagate(False)
    try:
      im=tk.PhotoImage(file=resource("assets/vedananya_app_icon.png")); im=im.subsample(4,4)
      self.logo=im; tk.Label(h,image=im,bg=NAVY).pack(side="left",padx=15,pady=6)
    except: tk.Label(h,text="◆",font=("Arial",30),fg=ORANGE,bg=NAVY).pack(side="left",padx=20)
    box=tk.Frame(h,bg=NAVY);box.pack(side="left",pady=12)
    tk.Label(box,text="VEDANANYA",font=("Arial",22,"bold"),fg="white",bg=NAVY).pack(anchor="w")
    tk.Label(box,text="INFOTECH ACADEMY  |  TYPING MASTER",font=("Arial",10,"bold"),fg="#DCEBFA",bg=NAVY).pack(anchor="w")
    self.profile=tk.Label(h,text="Student: Guest",bg=BLUE,fg="white",font=("Arial",10,"bold"),padx=12,pady=8);self.profile.pack(side="right",padx=20)
    nav=tk.Frame(self.root,bg="white");nav.pack(fill="x")
    for t,fn in [("Home",self.home),("Typing Test",self.test_page),("Practice",self.practice_page),("Kids Games",self.games_page),("My Results",self.results_page),("Teacher Portal",self.teacher_login),("Join Classroom",self.join_lan_page)]:
      tk.Button(nav,text=t,command=fn,bg="white",fg=NAVY,relief="flat",font=("Arial",10,"bold"),padx=11,pady=12).pack(side="left")
    self.body=tk.Frame(self.root,bg=PALE,padx=24,pady=20);self.body.pack(fill="both",expand=True)
    tk.Label(self.root,text="OFFLINE FIRST  •  Local student records  •  Classroom LAN mode available",bg=NAVY,fg="white",pady=7).pack(fill="x")
 def clear(self):
    for w in self.body.winfo_children():w.destroy()
 def heading(self,t,s=""):
    tk.Label(self.body,text=t,font=("Arial",23,"bold"),fg=NAVY,bg=PALE).pack(anchor="w")
    if s:tk.Label(self.body,text=s,font=("Arial",10),fg="#62778A",bg=PALE).pack(anchor="w",pady=(3,14))
 def save_result(self,code,name,mode,lang,duration,wpm,acc,correct,errors,typed):
    with self.con:
      self.con.execute("INSERT INTO results(code,name,mode,language,duration,wpm,accuracy,correct,errors,typed,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
      (code,name,mode,lang,duration,round(wpm,2),round(acc,2),correct,errors,typed,datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
 def set_profile(self,code,name):
    if not code or not name:messagebox.showwarning("Profile","Enter student ID and name.");return
    self.code,self.name=code,name;self.profile.config(text="Student: "+name)
    with self.con:
      self.con.execute("INSERT OR IGNORE INTO students(code,name,created) VALUES(?,?,?)",(code,name,datetime.now().strftime("%Y-%m-%d")))
      self.con.execute("UPDATE students SET name=? WHERE code=?",(name,code))
    messagebox.showinfo("Profile","Profile selected. Your results will be saved.")
 def home(self):
    self.clear();self.heading("Welcome to Typing Master","Practise, play and measure your progress — no internet connection needed.")
    row=tk.Frame(self.body,bg=PALE);row.pack(fill="x",pady=14)
    items=[("⌨  Typing Test","Timed tests with live speed, accuracy and error analysis.",self.test_page,BLUE),
           ("✦  Practice Lab","Choose English, Bengali or Hindi passages.",self.practice_page,GREEN),
           ("★  Kids Arcade","Word Rocket, Falling Words and Alphabet Sprint.",self.games_page,ORANGE)]
    for i,(t,d,fn,col) in enumerate(items):
      f=tk.Frame(row,bg="white",highlightbackground="#DCE6F0",highlightthickness=1,padx=18,pady=18);f.grid(row=0,column=i,sticky="nsew",padx=(0,10))
      tk.Label(f,text=t,font=("Arial",15,"bold"),fg=col,bg="white").pack(anchor="w")
      tk.Label(f,text=d,wraplength=260,justify="left",fg="#596E82",bg="white").pack(anchor="w",pady=10)
      tk.Button(f,text="Open →",command=fn,bg=col,fg="white",relief="flat",padx=14,pady=8).pack(anchor="w")
      row.grid_columnconfigure(i,weight=1)
    p=tk.LabelFrame(self.body,text="Student profile (optional for guest practice)",bg=PALE,fg=NAVY,padx=12,pady=12);p.pack(fill="x",pady=16)
    code=tk.Entry(p,width=18);name=tk.Entry(p,width=25)
    tk.Label(p,text="Student ID",bg=PALE).grid(row=0,column=0);code.grid(row=0,column=1,padx=6)
    tk.Label(p,text="Name",bg=PALE).grid(row=0,column=2);name.grid(row=0,column=3,padx=6)
    tk.Button(p,text="Use profile",command=lambda:self.set_profile(code.get().strip(),name.get().strip()),bg=NAVY,fg="white",relief="flat").grid(row=0,column=4,padx=8)
    tk.Label(self.body,text="Teacher first-run password: veda1234 — change it immediately in Teacher Portal → Settings.",fg=RED,bg=PALE).pack(anchor="w")
 def passages(self,lang):
    return self.con.execute("SELECT id,level,title,body FROM passages WHERE language=? ORDER BY id",(lang,)).fetchall()
 def test_page(self, forced=None, lan_exam=None):
    self.clear();self.heading("Typing Examination","Type the displayed passage. Your result is calculated automatically.")
    bar=tk.Frame(self.body,bg=PALE);bar.pack(fill="x")
    lang=lan_exam["language"] if lan_exam else tk.StringVar(value=self.lang)
    if not lan_exam:
      tk.Label(bar,text="Language",bg=PALE).pack(side="left")
      lc=ttk.Combobox(bar,textvariable=lang,values=list(LANGUAGES),state="readonly",width=12);lc.pack(side="left",padx=6)
    else:tk.Label(bar,text="Classroom exam: "+lan_exam["title"],bg=PALE,fg=NAVY,font=("Arial",11,"bold")).pack(side="left")
    tk.Label(bar,text="Duration",bg=PALE).pack(side="left",padx=(18,4))
    dur=ttk.Combobox(bar,values=["1","2","5","10","15","30"],state="readonly",width=6);dur.set(str(max(1,(lan_exam["duration"]//60) if lan_exam else 1)));dur.pack(side="left")
    items=self.passages(lang.get()) if not lan_exam else []
    passage=lan_exam["passage"] if lan_exam else (items[0][3] if items else "Please add passages in the Teacher Portal.")
    if not lan_exam:
      tk.Label(bar,text="Passage",bg=PALE).pack(side="left",padx=(14,4))
      pick=ttk.Combobox(bar,values=[x[1]+" — "+x[2] for x in items],state="readonly",width=25);pick.current(0 if items else -1);pick.pack(side="left")
      def choose(_=None):
        nonlocal passage
        if pick.current()>=0:
          passage=items[pick.current()][3]
          display.config(state="normal");display.delete("1.0","end");display.insert("1.0",passage);display.config(state="disabled")
          try: state["passage"]=passage
          except NameError: pass
      pick.bind("<<ComboboxSelected>>",choose)
    display=tk.Text(self.body,height=6,wrap="word",font=("Arial",13),bg="white",fg=INK,relief="flat",padx=12,pady=10)
    display.pack(fill="x",pady=12);display.insert("1.0",passage);display.config(state="disabled")
    status=tk.Frame(self.body,bg=PALE);status.pack(fill="x")
    timer=tk.Label(status,text="01:00",font=("Arial",20,"bold"),fg=ORANGE,bg=PALE);timer.pack(side="left",padx=8)
    live=tk.Label(status,text="WPM: 0  |  Accuracy: 100%",font=("Arial",12,"bold"),fg=NAVY,bg=PALE);live.pack(side="left",padx=25)
    entry=tk.Text(self.body,height=10,wrap="word",font=("Consolas",14),bg="white",fg=INK,relief="solid",bd=1,padx=12,pady=10)
    entry.pack(fill="both",expand=True,pady=8);entry.insert("1.0","Press Start, then type here.");entry.config(state="disabled")
    note=tk.Label(self.body,text="Backspace is enabled. Use the language input method configured in Windows for Bengali/Hindi.",bg=PALE,fg="#63788C");note.pack(anchor="w")
    state={"active":False,"start":0,"seconds":int(lan_exam["duration"] if lan_exam else 60),"passage":passage}
    def start():
      if state["active"]:return
      state["seconds"]=int(lan_exam["duration"] if lan_exam else int(dur.get())*60)
      state["start"]=time.time();state["active"]=True
      entry.config(state="normal");entry.delete("1.0","end");entry.focus_set();note.config(text="Test running. Keep typing until time ends or you submit.")
      tick()
    def metrics():
      typed=entry.get("1.0","end-1c");target=state["passage"]
      correct=sum(1 for i,ch in enumerate(typed) if i<len(target) and ch==target[i])
      errors=max(0,len(typed)-correct)
      elapsed=max(1,min(state["seconds"],int(time.time()-state["start"]))) if state["start"] else 1
      gross=(len(typed)/5)/(elapsed/60);wpm=max(0,gross-errors/(elapsed/60))
      acc=100*correct/max(1,len(typed))
      return typed,correct,errors,elapsed,wpm,acc
    def live_update(event=None):
      if state["active"]:
        _,_,_,_,w,a=metrics();live.config(text="Net WPM: %.1f  |  Accuracy: %.1f%%"%(w,a))
    entry.bind("<KeyRelease>",live_update)
    def finish():
      if not state["active"]:return
      state["active"]=False;typed,c,e,elapsed,w,a=metrics()
      entry.config(state="disabled")
      if lan_exam:
        payload={"pin":lan_exam["pin"],"code":self.code,"name":self.name,"language":lan_exam["language"],"duration":elapsed,"wpm":w,"accuracy":a,"correct":c,"errors":e,"typed":len(typed)}
        try:
          req=urllib.request.Request(lan_exam["server"]+"/result",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
          urllib.request.urlopen(req,timeout=5).read()
          note.config(text="Result sent to teacher computer.")
        except Exception as ex:note.config(text="Could not send result to teacher PC: "+str(ex))
      else:self.save_result(self.code,self.name,"Self Test",lang.get(),elapsed,w,a,c,e,len(typed))
      messagebox.showinfo("Your result","Student: %s\nNet WPM: %.1f\nAccuracy: %.1f%%\nCorrect characters: %d\nErrors: %d\n\nSelf-evaluation result."%(self.name,w,a,c,e))
    def tick():
      if not state["active"]:return
      left=max(0,state["seconds"]-int(time.time()-state["start"]));timer.config(text="%02d:%02d"%(left//60,left%60));live_update()
      if left==0:finish()
      else:self.root.after(250,tick)
    buttons=tk.Frame(self.body,bg=PALE);buttons.pack(anchor="w",pady=8)
    tk.Button(buttons,text="Start Test",command=start,bg=GREEN,fg="white",relief="flat",padx=18,pady=9).pack(side="left",padx=(0,8))
    tk.Button(buttons,text="Submit / Finish",command=finish,bg=NAVY,fg="white",relief="flat",padx=18,pady=9).pack(side="left")
 def practice_page(self):
    self.clear();self.heading("Practice Lab","Choose a language and passage. No timer pressure.")
    bar=tk.Frame(self.body,bg=PALE);bar.pack(fill="x")
    l=ttk.Combobox(bar,values=list(LANGUAGES),state="readonly",width=14);l.set(self.lang);l.pack(side="left")
    pick=ttk.Combobox(bar,state="readonly",width=42);pick.pack(side="left",padx=8)
    source=tk.Text(self.body,height=6,wrap="word",font=("Arial",13),bg="white",fg=INK,relief="flat",padx=12,pady=10);source.pack(fill="x",pady=10)
    entry=tk.Text(self.body,height=9,wrap="word",font=("Consolas",13),bg="white",relief="solid",bd=1,padx=12,pady=10);entry.pack(fill="both",expand=True)
    result=tk.Label(self.body,text="Type the passage, then evaluate your work.",bg=PALE,fg=NAVY);result.pack(anchor="w",pady=8)
    current=[]
    def load(_=None):
      current[:]=self.passages(l.get());pick["values"]=[x[1]+" — "+x[2] for x in current]
      if current:pick.current(0);source.config(state="normal");source.delete("1.0","end");source.insert("1.0",current[0][3]);source.config(state="disabled")
    def change(_=None):
      if pick.current()>=0:source.config(state="normal");source.delete("1.0","end");source.insert("1.0",current[pick.current()][3]);source.config(state="disabled")
    l.bind("<<ComboboxSelected>>",load);pick.bind("<<ComboboxSelected>>",change);load()
    def evaluate():
      if not current:return
      target=current[pick.current()][3];typed=entry.get("1.0","end-1c")
      c=sum(1 for i,ch in enumerate(typed) if i<len(target) and ch==target[i]);e=max(0,len(typed)-c)+max(0,len(target)-len(typed));a=c/max(1,len(typed))*100
      result.config(text="Self-evaluation  |  Typed: %d  |  Correct: %d  |  Errors: %d  |  Accuracy: %.1f%%"%(len(typed),c,e,a))
      self.save_result(self.code,self.name,"Practice",l.get(),0,0,a,c,e,len(typed))
    tk.Button(self.body,text="Evaluate my typing",command=evaluate,bg=GREEN,fg="white",relief="flat",padx=18,pady=9).pack(anchor="w")
 def games_page(self):
    self.clear();self.heading("Kids Typing Arcade","Play, practise and collect stars. Friendly games for young learners.")
    tabs=ttk.Notebook(self.body);tabs.pack(fill="both",expand=True)
    a=tk.Frame(tabs,bg=PALE,padx=20,pady=18);b=tk.Frame(tabs,bg=PALE,padx=20,pady=18);c=tk.Frame(tabs,bg=PALE,padx=20,pady=18)
    tabs.add(a,text="🚀 Word Rocket");tabs.add(b,text="☄ Falling Words");tabs.add(c,text="🔤 Alphabet Sprint")
    self.word_game(a);self.falling_game(b);self.alphabet_game(c)
 def word_game(self,parent):
    tk.Label(parent,text="WORD ROCKET 🚀",font=("Arial",20,"bold"),fg=ORANGE,bg=PALE).pack(pady=8)
    target=tk.Label(parent,text="READY?",font=("Arial",30,"bold"),fg=NAVY,bg=PALE);target.pack(pady=10)
    score=tk.Label(parent,text="⭐ Stars: 0",font=("Arial",16,"bold"),fg=ORANGE,bg=PALE);score.pack()
    inp=tk.Entry(parent,font=("Arial",18),justify="center",width=22);inp.pack(pady=12)
    msg=tk.Label(parent,text="Press Start and type each word correctly.",bg=PALE,fg=INK);msg.pack()
    st={"score":0,"word":"","run":False}
    def nextw():
      st["word"]=random.choice(WORDS);target.config(text=st["word"]);inp.delete(0,"end");inp.focus_set()
    def start():st["score"]=0;st["run"]=True;score.config(text="⭐ Stars: 0");nextw();msg.config(text="Go! Type the word.")
    def check(event=None):
      if not st["run"]:return
      if inp.get().strip().upper()==st["word"]:
        st["score"]+=1;score.config(text="⭐ Stars: %d"%st["score"]);msg.config(text="🎉 Excellent! +1 star");self.root.after(450,nextw)
      else:msg.config(text="Almost! Check the spelling and try again.")
    inp.bind("<Return>",check)
    tk.Button(parent,text="Start Game",command=start,bg=GREEN,fg="white",relief="flat",padx=18,pady=9).pack(pady=8)
 def falling_game(self,parent):
    tk.Label(parent,text="FALLING WORDS ☄",font=("Arial",20,"bold"),fg=BLUE,bg=PALE).pack()
    tk.Label(parent,text="Type the word shown before the next one appears.",bg=PALE,fg=INK).pack(pady=6)
    target=tk.Label(parent,text="READY?",font=("Arial",28,"bold"),fg=NAVY,bg=PALE);target.pack(pady=12)
    inp=tk.Entry(parent,font=("Arial",18),justify="center",width=22);inp.pack(pady=8)
    score=tk.Label(parent,text="⭐ Score: 0",font=("Arial",14,"bold"),fg=ORANGE,bg=PALE);score.pack()
    msg=tk.Label(parent,text="Start the game to begin.",bg=PALE);msg.pack(pady=6)
    st={"score":0,"word":"","run":False,"left":30}
    def nextw():
      st["word"]=random.choice(WORDS);target.config(text=st["word"]);inp.delete(0,"end")
    def tick():
      if not st["run"]:return
      st["left"]-=1;msg.config(text="Time left: %ds"%st["left"])
      if st["left"]<=0:st["run"]=False;messagebox.showinfo("Game over","Your score: %d"%st["score"]);return
      self.root.after(1000,tick)
    def start():
      st.update(score=0,run=True,left=30);score.config(text="⭐ Score: 0");nextw();inp.focus_set();tick()
    def check(event=None):
      if st["run"] and inp.get().strip().upper()==st["word"]:
        st["score"]+=1;score.config(text="⭐ Score: %d"%st["score"]);nextw()
    inp.bind("<Return>",check)
    tk.Button(parent,text="Start 30-second game",command=start,bg=GREEN,fg="white",relief="flat",padx=16,pady=8).pack(pady=8)
 def alphabet_game(self,parent):
    tk.Label(parent,text="ALPHABET SPRINT 🔤",font=("Arial",20,"bold"),fg=GREEN,bg=PALE).pack()
    tk.Label(parent,text="Type the alphabet from A to Z in order.",bg=PALE).pack(pady=8)
    prompt=tk.Label(parent,text="A",font=("Arial",36,"bold"),fg=NAVY,bg=PALE);prompt.pack(pady=10)
    inp=tk.Entry(parent,font=("Arial",18),justify="center",width=10);inp.pack()
    msg=tk.Label(parent,text="Press Start, then type the displayed letter.",bg=PALE);msg.pack(pady=8)
    st={"i":0,"run":False,"start":0}
    def start():st.update(i=0,run=True,start=time.time());prompt.config(text="A");inp.delete(0,"end");inp.focus_set();msg.config(text="Let's go!")
    def check(event=None):
      if not st["run"]:return
      expected=chr(65+st["i"])
      if inp.get().strip().upper()==expected:
        st["i"]+=1;inp.delete(0,"end")
        if st["i"]>=26:
          st["run"]=False;msg.config(text="🏆 Completed in %.1f seconds!"%(time.time()-st["start"]));prompt.config(text="WIN!")
        else:prompt.config(text=chr(65+st["i"]))
    inp.bind("<KeyRelease>",check)
    tk.Button(parent,text="Start Sprint",command=start,bg=GREEN,fg="white",relief="flat",padx=16,pady=8).pack(pady=8)
 def results_page(self):
    self.clear();self.heading("My Results","Results saved locally on this computer.")
    tree=ttk.Treeview(self.body,columns=("date","name","mode","lang","wpm","acc","errors"),show="headings",height=17)
    for col,title,width in [("date","Date",145),("name","Student",115),("mode","Mode",100),("lang","Language",90),("wpm","Net WPM",85),("acc","Accuracy",85),("errors","Errors",70)]:
      tree.heading(col,text=title);tree.column(col,width=width,anchor="center")
    tree.pack(fill="both",expand=True)
    for r in self.con.execute("SELECT created,name,mode,language,wpm,accuracy,errors FROM results ORDER BY id DESC LIMIT 300"):tree.insert("","end",values=r)
    actions=tk.Frame(self.body,bg=PALE);actions.pack(anchor="w",pady=10)
    tk.Button(actions,text="Export CSV",command=self.export_csv,bg=NAVY,fg="white",relief="flat",padx=15,pady=8).pack(side="left",padx=3)
    tk.Button(actions,text="Export Excel",command=self.export_xlsx,bg=GREEN,fg="white",relief="flat",padx=15,pady=8).pack(side="left",padx=3)
    tk.Button(actions,text="PDF Report",command=self.export_pdf,bg=ORANGE,fg="white",relief="flat",padx=15,pady=8).pack(side="left",padx=3)
 def export_csv(self):
    p=filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")],initialfile="Vedananya_Results.csv")
    if not p:return
    rows=self.con.execute("SELECT code,name,mode,language,duration,wpm,accuracy,correct,errors,typed,created FROM results ORDER BY id DESC").fetchall()
    with open(p,"w",newline="",encoding="utf-8-sig") as f:
      w=csv.writer(f);w.writerow(["Student ID","Name","Mode","Language","Duration seconds","Net WPM","Accuracy","Correct","Errors","Typed","Date"]);w.writerows(rows)
    messagebox.showinfo("Export","CSV report saved.")
 def export_xlsx(self):
    path=filedialog.asksaveasfilename(defaultextension=".xlsx",filetypes=[("Excel workbook","*.xlsx")],initialfile="Vedananya_Typing_Results.xlsx")
    if not path:return
    wb=Workbook();ws=wb.active;ws.title="Typing Results"
    headers=["Student ID","Name","Mode","Language","Duration (sec)","Net WPM","Accuracy (%)","Correct","Errors","Typed","Date"]
    ws.append(headers)
    for r in self.con.execute("SELECT code,name,mode,language,duration,wpm,accuracy,correct,errors,typed,created FROM results ORDER BY id DESC"):
      ws.append(list(r))
    for cell in ws[1]:
      cell.font=Font(bold=True,color="FFFFFF");cell.fill=PatternFill("solid",fgColor="12477C")
      cell.alignment=Alignment(horizontal="center")
    for col in ws.columns:
      letter=col[0].column_letter
      ws.column_dimensions[letter].width=min(26,max(14,max(len(str(c.value or "")) for c in col)+2))
    wb.save(path);messagebox.showinfo("Export","Excel workbook saved.")
 def export_pdf(self):
    path=filedialog.asksaveasfilename(defaultextension=".pdf",filetypes=[("PDF","*.pdf")],initialfile="Vedananya_Typing_Report.pdf")
    if not path:return
    rows=self.con.execute("SELECT created,code,name,mode,language,wpm,accuracy,errors FROM results ORDER BY id DESC LIMIT 500").fetchall()
    styles=getSampleStyleSheet()
    story=[Paragraph("VEDANANYA INFOTECH ACADEMY",ParagraphStyle("brand",parent=styles["Title"],textColor=colors.HexColor(NAVY),alignment=TA_CENTER)),
           Paragraph("Typing Performance Report",ParagraphStyle("sub",parent=styles["Heading2"],alignment=TA_CENTER)),
           Spacer(1,16)]
    data=[["Date","Student ID","Student","Mode","Language","Net WPM","Accuracy","Errors"]]
    for r in rows:data.append([str(x) for x in r])
    table=Table(data,repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor(NAVY)),("TEXTCOLOR",(0,0),(-1,0),colors.white),
      ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#B8C9D9")),("FONTSIZE",(0,0),(-1,-1),7),
      ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#EFF5FB")]),("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
    story.extend([table,Spacer(1,12),Paragraph("Generated offline by Vedananya Typing Master.",styles["Italic"])])
    SimpleDocTemplate(path,pagesize=A4,rightMargin=24,leftMargin=24,topMargin=28,bottomMargin=28).build(story)
    messagebox.showinfo("Export","PDF report saved.")
 def teacher_login(self):
    pw=simpledialog.askstring("Teacher Portal","Teacher password",show="*")
    if pw is None:return
    saved=self.con.execute("SELECT value FROM settings WHERE key='admin_hash'").fetchone()[0]
    if hashlib.sha256(pw.encode()).hexdigest()!=saved:messagebox.showerror("Access denied","Incorrect password.");return
    self.teacher_page()
 def teacher_page(self):
    self.clear();self.heading("Teacher Portal","Manage student records, passages, exams, classroom LAN and backups.")
    tabs=ttk.Notebook(self.body);tabs.pack(fill="both",expand=True)
    for title,fn in [("Students",self.teacher_students),("Passages",self.teacher_passages),("Examinations",self.teacher_exams),("Results",self.teacher_results),("LAN Classroom",self.teacher_lan),("Settings & Backup",self.teacher_settings)]:
      frame=tk.Frame(tabs,bg=PALE,padx=12,pady=12);tabs.add(frame,text=title);fn(frame)
 def teacher_students(self,p):
    form=tk.Frame(p,bg=PALE);form.pack(fill="x")
    n,c,b=tk.Entry(form,width=20),tk.Entry(form,width=14),tk.Entry(form,width=16)
    for label,w in [("Name",n),("Student ID",c),("Batch",b)]:tk.Label(form,text=label,bg=PALE).pack(side="left");w.pack(side="left",padx=5)
    tree=ttk.Treeview(p,columns=("code","name","batch","created"),show="headings",height=13)
    for x in ("code","name","batch","created"):tree.heading(x,text=x.title());tree.column(x,width=150)
    tree.pack(fill="both",expand=True,pady=8)
    def refresh():
      tree.delete(*tree.get_children())
      for r in self.con.execute("SELECT code,name,batch,created FROM students ORDER BY name"):tree.insert("","end",values=r)
    def add():
      if not n.get().strip() or not c.get().strip():messagebox.showwarning("Student","Name and ID required.");return
      try:
        with self.con:self.con.execute("INSERT INTO students(code,name,batch,created) VALUES(?,?,?,?)",(c.get().strip(),n.get().strip(),b.get().strip(),datetime.now().strftime("%Y-%m-%d")))
        refresh();n.delete(0,"end");c.delete(0,"end");b.delete(0,"end")
      except sqlite3.IntegrityError:messagebox.showerror("Student","Student ID already exists.")
    def delete():
      if tree.selection():
        code=tree.item(tree.selection()[0],"values")[0]
        if messagebox.askyesno("Delete","Delete student "+code+"? Results are retained."):
          with self.con:self.con.execute("DELETE FROM students WHERE code=?",(code,))
          refresh()
    tk.Button(form,text="Add student",command=add,bg=GREEN,fg="white",relief="flat").pack(side="left",padx=8)
    tk.Button(form,text="Delete selected",command=delete,bg=RED,fg="white",relief="flat").pack(side="left")
    refresh()
 def teacher_passages(self,p):
    tk.Label(p,text="Create a passage",font=("Arial",13,"bold"),fg=NAVY,bg=PALE).pack(anchor="w")
    row=tk.Frame(p,bg=PALE);row.pack(fill="x",pady=6)
    lang=ttk.Combobox(row,values=list(LANGUAGES),state="readonly",width=14);lang.set("English");lang.pack(side="left")
    level=ttk.Combobox(row,values=["Beginner","Intermediate","Advanced"],state="readonly",width=15);level.set("Beginner");level.pack(side="left",padx=6)
    title=tk.Entry(p,width=70);title.pack(anchor="w",pady=5);title.insert(0,"Passage title")
    body=tk.Text(p,height=8,wrap="word");body.pack(fill="x",pady=5)
    def save():
      if not title.get().strip() or not body.get("1.0","end-1c").strip():messagebox.showwarning("Passage","Enter title and passage.");return
      with self.con:self.con.execute("INSERT INTO passages(language,level,title,body) VALUES(?,?,?,?)",(lang.get(),level.get(),title.get().strip(),body.get("1.0","end-1c").strip()))
      messagebox.showinfo("Saved","Passage added.")
    tk.Button(p,text="Save passage",command=save,bg=BLUE,fg="white",relief="flat",padx=15,pady=8).pack(anchor="w")
 def teacher_exams(self,p):
    tk.Label(p,text="Create and activate a classroom examination",font=("Arial",13,"bold"),fg=NAVY,bg=PALE).pack(anchor="w")
    title=tk.Entry(p,width=48);title.pack(anchor="w",pady=5);title.insert(0,"Typing Examination")
    row=tk.Frame(p,bg=PALE);row.pack(anchor="w",pady=5)
    lang=ttk.Combobox(row,values=list(LANGUAGES),state="readonly",width=14);lang.set("English");lang.pack(side="left")
    duration=ttk.Combobox(row,values=["60","120","300","600","900","1800"],state="readonly",width=10);duration.set("300");duration.pack(side="left",padx=6)
    passage=ttk.Combobox(p,state="readonly",width=75);passage.pack(anchor="w",pady=5)
    def refresh(*_):
      self.exam_passages=self.passages(lang.get());passage["values"]=[x[1]+" — "+x[2] for x in self.exam_passages]
      if self.exam_passages:passage.current(0)
    lang.bind("<<ComboboxSelected>>",refresh);refresh()
    pin=tk.Entry(p,width=20);pin.pack(anchor="w",pady=5);pin.insert(0,secrets.token_hex(3).upper())
    tk.Label(p,text="Exam PIN (students need this to submit to the teacher PC)",bg=PALE).pack(anchor="w")
    def create():
      if not self.exam_passages:return
      selected=self.exam_passages[max(0,passage.current())][3]
      with self.con:
        self.con.execute("UPDATE exams SET active=0")
        self.con.execute("INSERT INTO exams(title,language,duration,passage,pin,active,created) VALUES(?,?,?,?,?,1,?)",(title.get(),lang.get(),int(duration.get()),selected,pin.get().strip(),datetime.now().isoformat()))
      messagebox.showinfo("Exam active","Examination is now active. Start the LAN service in the LAN Classroom tab.")
    tk.Button(p,text="Create / Activate Exam",command=create,bg=GREEN,fg="white",relief="flat",padx=16,pady=9).pack(anchor="w",pady=8)
    def stop_exam():
      with self.con:self.con.execute("UPDATE exams SET active=0")
      messagebox.showinfo("Examination","Active examination stopped.")
    tk.Button(p,text="Stop active exam",command=stop_exam,bg=RED,fg="white",relief="flat",padx=16,pady=8).pack(anchor="w")
 def teacher_results(self,p):
    tree=ttk.Treeview(p,columns=("date","code","name","mode","lang","wpm","acc","errors"),show="headings",height=16)
    for x in ("date","code","name","mode","lang","wpm","acc","errors"):tree.heading(x,text=x.title());tree.column(x,width=115,anchor="center")
    tree.pack(fill="both",expand=True)
    for r in self.con.execute("SELECT created,code,name,mode,language,wpm,accuracy,errors FROM results ORDER BY id DESC LIMIT 500"):tree.insert("","end",values=r)
    actions=tk.Frame(p,bg=PALE);actions.pack(anchor="w",pady=8)
    tk.Button(actions,text="CSV",command=self.export_csv,bg=NAVY,fg="white",relief="flat",padx=12,pady=7).pack(side="left",padx=3)
    tk.Button(actions,text="Excel",command=self.export_xlsx,bg=GREEN,fg="white",relief="flat",padx=12,pady=7).pack(side="left",padx=3)
    tk.Button(actions,text="PDF report",command=self.export_pdf,bg=ORANGE,fg="white",relief="flat",padx=12,pady=7).pack(side="left",padx=3)
    tk.Button(actions,text="Certificate for selected result",command=lambda:self.make_certificate(tree),bg=BLUE,fg="white",relief="flat",padx=12,pady=7).pack(side="left",padx=3)
 def make_certificate(self,tree):
    if not tree.selection():
      messagebox.showwarning("Certificate","Select a student's result first.");return
    row=tree.item(tree.selection()[0],"values")
    # Results tree order: date, code, name, mode, language, wpm, accuracy, errors
    path=filedialog.asksaveasfilename(defaultextension=".pdf",filetypes=[("PDF certificate","*.pdf")],
                                      initialfile="Typing_Certificate_"+str(row[2]).replace(" ","_")+".pdf")
    if not path:return
    styles=getSampleStyleSheet()
    title=ParagraphStyle("certtitle",parent=styles["Title"],fontSize=26,textColor=colors.HexColor(NAVY),alignment=TA_CENTER,spaceAfter=28)
    center=ParagraphStyle("cent",parent=styles["Normal"],fontSize=15,leading=24,alignment=TA_CENTER)
    story=[Spacer(1,45),Paragraph("VEDANANYA INFOTECH ACADEMY",title),
           Paragraph("CERTIFICATE OF TYPING PRACTICE",ParagraphStyle("ct",parent=title,fontSize=18,textColor=colors.HexColor(ORANGE))),
           Spacer(1,30),Paragraph("This is to acknowledge that",center),Spacer(1,12),
           Paragraph("<b>"+str(row[2])+"</b>",ParagraphStyle("student",parent=center,fontSize=25,textColor=colors.HexColor(NAVY))),
           Spacer(1,18),Paragraph("completed a typing practice assessment with the following performance:",center),Spacer(1,18),
           Paragraph("<b>Net speed:</b> "+str(row[5])+" WPM &nbsp;&nbsp; <b>Accuracy:</b> "+str(row[6])+"% &nbsp;&nbsp; <b>Errors:</b> "+str(row[7]),center),
           Spacer(1,22),Paragraph("Assessment date: "+str(row[0]),center),Spacer(1,55),
           Paragraph("__________________________<br/>Authorized Signature",center)]
    doc=SimpleDocTemplate(path,pagesize=A4,rightMargin=48,leftMargin=48,topMargin=40,bottomMargin=40)
    doc.build(story);messagebox.showinfo("Certificate","Practice certificate PDF created. It is not an accredited qualification.")
 def teacher_lan(self,p):
    tk.Label(p,text="Local classroom network",font=("Arial",14,"bold"),fg=NAVY,bg=PALE).pack(anchor="w")
    tk.Label(p,text="Connect student PCs and the teacher PC to the same Wi-Fi router or Ethernet LAN. Internet is not needed.",bg=PALE,wraplength=750,justify="left").pack(anchor="w",pady=8)
    addr="http://%s:8765"%get_ip()
    tk.Label(p,text="Teacher PC address: "+addr,font=("Arial",13,"bold"),fg=BLUE,bg=PALE).pack(anchor="w",pady=8)
    status=tk.Label(p,text="Server stopped",bg=PALE,fg=RED);status.pack(anchor="w")
    def start():
      try:self.host.start();status.config(text="Classroom server running at "+addr,fg=GREEN);messagebox.showinfo("LAN server","Allow Vedananya Typing Master through Windows Firewall on private networks if prompted.")
      except OSError as e:messagebox.showerror("LAN server",str(e))
    def stop():self.host.stop();status.config(text="Server stopped",fg=RED)
    tk.Button(p,text="Start classroom server",command=start,bg=GREEN,fg="white",relief="flat",padx=14,pady=8).pack(anchor="w",pady=5)
    tk.Button(p,text="Stop server",command=stop,bg=RED,fg="white",relief="flat",padx=14,pady=8).pack(anchor="w")
 def join_lan_page(self):
    self.clear();self.heading("Join Classroom Examination","Enter the teacher computer address and examination PIN.")
    host=tk.Entry(self.body,width=40);host.insert(0,"http://192.168.1.10:8765");host.pack(anchor="w",pady=6)
    pin=tk.Entry(self.body,width=20);pin.pack(anchor="w",pady=6)
    code=tk.Entry(self.body,width=25);code.insert(0,self.code);code.pack(anchor="w",pady=6)
    name=tk.Entry(self.body,width=25);name.insert(0,self.name if self.name!="Guest" else "Student");name.pack(anchor="w",pady=6)
    for label,w in [("Teacher PC address",host),("Exam PIN",pin),("Student ID",code),("Student name",name)]:tk.Label(self.body,text=label,bg=PALE,fg=NAVY).pack(anchor="w")
    def join():
      try:
        server=host.get().strip().rstrip("/")
        with urllib.request.urlopen(server+"/exam?pin="+quote(pin.get().strip()),timeout=5) as r:exam=json.loads(r.read().decode())
        self.set_profile(code.get().strip(),name.get().strip())
        exam["pin"]=pin.get().strip()
        exam["server"]=server
        self.test_page(lan_exam=exam)
      except Exception as e:messagebox.showerror("Connection failed","Cannot join classroom. Check the IP address, firewall, server and exam PIN.\n\n"+str(e))
    tk.Button(self.body,text="Connect and start exam",command=join,bg=GREEN,fg="white",relief="flat",padx=18,pady=10).pack(anchor="w",pady=12)
 def teacher_settings(self,p):
    tk.Label(p,text="Change teacher password",font=("Arial",13,"bold"),fg=NAVY,bg=PALE).pack(anchor="w")
    old=tk.Entry(p,show="*",width=30);new=tk.Entry(p,show="*",width=30)
    for label,w in [("Current password",old),("New password (minimum 8 characters)",new)]:tk.Label(p,text=label,bg=PALE).pack(anchor="w",pady=(8,2));w.pack(anchor="w")
    def change():
      saved=self.con.execute("SELECT value FROM settings WHERE key='admin_hash'").fetchone()[0]
      if hashlib.sha256(old.get().encode()).hexdigest()!=saved:messagebox.showerror("Password","Current password incorrect.");return
      if len(new.get())<8:messagebox.showwarning("Password","Use at least 8 characters.");return
      with self.con:self.con.execute("UPDATE settings SET value=? WHERE key='admin_hash'",(hashlib.sha256(new.get().encode()).hexdigest(),))
      messagebox.showinfo("Password","Password updated.")
    tk.Button(p,text="Update password",command=change,bg=BLUE,fg="white",relief="flat",padx=14,pady=8).pack(anchor="w",pady=8)
    tk.Label(p,text="Backup and restore local database",font=("Arial",13,"bold"),fg=NAVY,bg=PALE).pack(anchor="w",pady=(18,5))
    def backup():
      path=filedialog.asksaveasfilename(defaultextension=".db",filetypes=[("Database","*.db")],initialfile="Vedananya_Backup.db")
      if path:
        dest=sqlite3.connect(path);self.con.backup(dest);dest.close();messagebox.showinfo("Backup","Backup saved.")
    def restore():
      path=filedialog.askopenfilename(filetypes=[("Database","*.db")])
      if path and messagebox.askyesno("Restore","Replace current database with this backup? Close the app after restore and reopen it."):
        self.con.close()
        import shutil;shutil.copy2(path,DB)
        messagebox.showinfo("Restore","Database restored. Restart the application.")
    tk.Button(p,text="Create backup",command=backup,bg=GREEN,fg="white",relief="flat",padx=14,pady=8).pack(anchor="w",pady=4)
    tk.Button(p,text="Restore backup",command=restore,bg=ORANGE,fg="white",relief="flat",padx=14,pady=8).pack(anchor="w",pady=4)
 def close(self):
    try:self.host.stop()
    except:pass
    self.root.destroy()

if __name__=="__main__":
 root=tk.Tk();app=App(root);root.protocol("WM_DELETE_WINDOW",app.close);root.mainloop()
