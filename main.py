import os, sys, sqlite3, tkinter as tk, random, time, threading, json, socket, hashlib, secrets, csv, urllib.request, urllib.error
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from tkinter import ttk, messagebox, filedialog, simpledialog
from PIL import Image, ImageChops, ImageTk
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote

APP = "Vedananya Typing Master V2.2"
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
    # Branded header: use the full academy logo, not the square app icon.
    h=tk.Frame(self.root,bg=NAVY,height=104); h.pack(fill="x"); h.pack_propagate(False)
    try:
      logo=Image.open(resource("assets/vedananya_logo.jpg")).convert("RGB")
      bg=Image.new("RGB",logo.size,(255,255,255))
      diff=ImageChops.difference(logo,bg).convert("L").point(lambda x: 255 if x>24 else 0)
      bbox=diff.getbbox()
      if bbox: logo=logo.crop(bbox)
      logo.thumbnail((265,88),Image.Resampling.LANCZOS)
      tile=Image.new("RGB",(285,94),(255,255,255))
      tile.paste(logo,((285-logo.width)//2,(94-logo.height)//2))
      self.brand_logo=ImageTk.PhotoImage(tile)
      tk.Label(h,image=self.brand_logo,bg="white",bd=0).pack(side="left",padx=12,pady=5)
    except Exception:
      tk.Label(h,text="VEDANANYA",font=("Arial",22,"bold"),fg="white",bg=NAVY).pack(side="left",padx=18)
    box=tk.Frame(h,bg=NAVY);box.pack(side="left",pady=18)
    tk.Label(box,text="TYPING MASTER",font=("Arial",23,"bold"),fg="white",bg=NAVY).pack(anchor="w")
    tk.Label(box,text="LEARN  •  PRACTISE  •  PLAY  •  IMPROVE",font=("Arial",10,"bold"),fg="#F9B44C",bg=NAVY).pack(anchor="w")
    self.profile=tk.Label(h,text="Student: Guest",bg=BLUE,fg="white",font=("Arial",10,"bold"),padx=12,pady=8);self.profile.pack(side="right",padx=18)
    nav=tk.Frame(self.root,bg="white",highlightbackground="#D8E4F0",highlightthickness=1);nav.pack(fill="x")
    for t,fn in [("⌂ Home",self.home),("⌨ Typing Test",self.test_page),("✦ Practice",self.practice_page),("★ Kids Arcade",self.games_page),("▤ My Results",self.results_page),("♙ Teacher Portal",self.teacher_login),("◎ Join Classroom",self.join_lan_page)]:
      b=tk.Button(nav,text=t,command=fn,bg="white",activebackground="#EAF3FC",activeforeground=BLUE,fg=NAVY,relief="flat",font=("Arial",9,"bold"),padx=10,pady=12,cursor="hand2")
      b.pack(side="left",fill="x",expand=True)
      b.bind("<Enter>",lambda e,w=b:w.config(bg="#EAF3FC"));b.bind("<Leave>",lambda e,w=b:w.config(bg="white"))
    self.body=tk.Frame(self.root,bg=PALE,padx=24,pady=18);self.body.pack(fill="both",expand=True)
    tk.Label(self.root,text="OFFLINE FIRST   •   STUDENT PROFILES   •   CLASSROOM LAN   •   PERFORMANCE TRACKING",bg=NAVY,fg="#DCEBFA",pady=7,font=("Arial",9,"bold")).pack(fill="x")
 def animate_ambient(self, canvas, count=24, palette=("#F28C00", "#8CC8F2", "#FFFFFF")):
    """Lightweight 30 FPS ambient particles; independent of typing/game timers."""
    particles=[]
    def seed(_event=None):
      if not canvas.winfo_exists(): return
      w=max(320,canvas.winfo_width()); h=max(120,canvas.winfo_height())
      if not particles:
        for _ in range(count):
          x=random.randint(4,w-4); y=random.randint(4,h-4); r=random.choice((1,2,3))
          item=canvas.create_oval(x-r,y-r,x+r,y+r,fill=random.choice(palette),outline="",tags=("ambient",))
          particles.append([item,x,y,r,random.choice((-1,1)),random.uniform(.25,1.0)])
        canvas.tag_lower("ambient")
      for q in particles:
        item,x,y,r,d,v=q
        y += d*v
        if y < 3 or y > h-3: d *= -1
        x += random.choice((-0.25,0,0.25))
        if x < 3: x=w-3
        if x > w-3: x=3
        q[1:5]=[x,y,r,d]
        canvas.coords(item,x-r,y-r,x+r,y+r)
      self.root.after(33,seed)
    canvas.bind("<Configure>", lambda e: None, add="+")
    seed()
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
    self.clear()
    hero=tk.Canvas(self.body,height=235,bg=NAVY,highlightthickness=0)
    hero.pack(fill="x",pady=(0,14))
    hero.create_oval(770,-110,1080,200,fill="#1769AA",outline="")
    hero.create_oval(875,115,1030,270,fill="#1C5A91",outline="")
    hero.create_text(34,45,anchor="w",text="YOUR TYPING JOURNEY STARTS HERE",fill="#FFC36A",font=("Arial",11,"bold"))
    hero.create_text(34,91,anchor="w",text="Type faster. Play smarter.",fill="white",font=("Arial",27,"bold"))
    hero.create_text(36,132,anchor="w",text="Build speed, accuracy and confidence — one challenge at a time.",fill="#DCEBFA",font=("Arial",11))
    hero.create_text(900,88,text="⌨",fill="white",font=("Arial",74,"bold"))
    hero.create_text(900,157,text="LEVEL UP YOUR SKILLS",fill="#FFD28A",font=("Arial",10,"bold"))
    self.animate_ambient(hero, 28)
    particles=[]
    for i in range(18):
      x=random.randint(520,1080);y=random.randint(8,220);r=random.randint(2,5)
      item=hero.create_oval(x-r,y-r,x+r,y+r,fill=random.choice(["#F28C00","#8CC8F2","#FFFFFF"]),outline="")
      particles.append((item,x,y,r,random.choice([-1,1]),random.uniform(.35,1.0)))
    # Keep animation state independent of widget redraws.
    particle_state=[[it,x,y,r,d,v] for it,x,y,r,d,v in particles]
    def drift():
      if not hero.winfo_exists():return
      for q in particle_state:
        it,x,y,r,d,v=q;y+=d*v*2
        if y<5 or y>228:d=-d;y+=d*v*2
        q[2]=y;q[4]=d;hero.coords(it,x-r,y-r,x+r,y+r)
      self.root.after(33,drift)
    drift()
    actions=tk.Frame(self.body,bg=PALE);actions.pack(fill="x",pady=(0,12))
    cards=[("⌨","Typing Test","Timed challenge with live WPM, accuracy and detailed self-evaluation.",self.test_page,BLUE,"START TEST"),
           ("✦","Practice Studio","Choose a language and practise at your own pace.",self.practice_page,GREEN,"PRACTISE NOW"),
           ("🚀","Kids Arcade","Animated word challenges, falling targets and keyboard missions.",self.games_page,ORANGE,"PLAY GAMES")]
    for i,(ico,title,desc,fn,col,cta) in enumerate(cards):
      card=tk.Frame(actions,bg="white",highlightbackground="#D7E3EF",highlightthickness=1,padx=16,pady=13)
      card.grid(row=0,column=i,sticky="nsew",padx=(0 if i==0 else 9,0));actions.grid_columnconfigure(i,weight=1)
      tk.Label(card,text=ico,font=("Arial",25,"bold"),bg="white",fg=col).pack(anchor="w")
      tk.Label(card,text=title,font=("Arial",15,"bold"),bg="white",fg=NAVY).pack(anchor="w",pady=(4,2))
      tk.Label(card,text=desc,font=("Arial",9),bg="white",fg="#5B7186",wraplength=245,justify="left",height=3).pack(anchor="w")
      b=tk.Button(card,text=cta+"  →",command=fn,bg=col,activebackground=NAVY,fg="white",activeforeground="white",relief="flat",font=("Arial",9,"bold"),padx=12,pady=8,cursor="hand2");b.pack(anchor="w",pady=(8,0))
      for w in (card,):
        w.bind("<Enter>",lambda e,f=card:f.config(highlightbackground=col,highlightthickness=2))
        w.bind("<Leave>",lambda e,f=card:f.config(highlightbackground="#D7E3EF",highlightthickness=1))
    lower=tk.Frame(self.body,bg=PALE);lower.pack(fill="x",pady=3)
    p=tk.LabelFrame(lower,text="  STUDENT PROFILE  ",bg="white",fg=NAVY,font=("Arial",10,"bold"),padx=12,pady=10,highlightbackground="#D7E3EF",highlightthickness=1);p.pack(side="left",fill="both",expand=True,padx=(0,10))
    code=tk.Entry(p,width=18,font=("Arial",10),relief="solid",bd=1);name=tk.Entry(p,width=24,font=("Arial",10),relief="solid",bd=1)
    tk.Label(p,text="Student ID",bg="white",fg="#5B7186").grid(row=0,column=0,sticky="w");code.grid(row=1,column=0,padx=(0,12),pady=4)
    tk.Label(p,text="Student Name",bg="white",fg="#5B7186").grid(row=0,column=1,sticky="w");name.grid(row=1,column=1,padx=(0,12),pady=4)
    tk.Button(p,text="SAVE PROFILE",command=lambda:self.set_profile(code.get().strip(),name.get().strip()),bg=NAVY,fg="white",relief="flat",font=("Arial",9,"bold"),padx=12,pady=7).grid(row=1,column=2)
    stats=tk.Frame(lower,bg="#FFF3E1",padx=16,pady=12);stats.pack(side="right",fill="y")
    count=self.con.execute("SELECT COUNT(*) FROM results").fetchone()[0]
    best=self.con.execute("SELECT COALESCE(MAX(wpm),0) FROM results WHERE code=?",(self.code,)).fetchone()[0]
    tk.Label(stats,text="YOUR PRACTICE SNAPSHOT",bg="#FFF3E1",fg="#A85C00",font=("Arial",9,"bold")).pack(anchor="w")
    tk.Label(stats,text="%s sessions   •   %.1f best WPM"%(count,best),bg="#FFF3E1",fg=NAVY,font=("Arial",12,"bold")).pack(anchor="w",pady=(5,0))
    tk.Label(self.body,text="Teacher first-run password: veda1234 — change it immediately in Teacher Portal → Settings.",fg=RED,bg=PALE,font=("Arial",8)).pack(anchor="w",pady=(8,0))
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
    self.clear();self.heading("KIDS TYPING ARCADE","Three colourful mini-games. Beat your personal best and build keyboard confidence!")
    style=ttk.Style();style.configure("Arcade.TNotebook",background=PALE,tabmargins=[4,4,4,0]);style.configure("Arcade.TNotebook.Tab",padding=[18,10],font=("Arial",10,"bold"))
    tabs=ttk.Notebook(self.body,style="Arcade.TNotebook");tabs.pack(fill="both",expand=True)
    a=tk.Frame(tabs,bg="#F0F7FF",padx=18,pady=14);b=tk.Frame(tabs,bg="#FFF5E8",padx=18,pady=14);c=tk.Frame(tabs,bg="#F0FAF4",padx=18,pady=14)
    tabs.add(a,text="🚀  WORD ROCKET");tabs.add(b,text="☄  FALLING WORDS");tabs.add(c,text="🔤  ALPHABET SPRINT")
    self.word_game(a);self.falling_game(b);self.alphabet_game(c)
 def word_game(self,parent):
    tk.Label(parent,text="WORD ROCKET",font=("Arial",21,"bold"),fg=NAVY,bg="#F0F7FF").pack(anchor="w")
    tk.Label(parent,text="Fuel the rocket by typing each target word before time runs out.",fg="#58718A",bg="#F0F7FF").pack(anchor="w",pady=(2,10))
    canvas=tk.Canvas(parent,height=190,bg="#102D50",highlightthickness=0);canvas.pack(fill="x",pady=5)
    canvas.create_oval(770,-90,990,130,fill="#174D7B",outline="")
    self.animate_ambient(canvas, 26, ("#F28C00", "#8CC8F2", "#FFFFFF"))
    canvas.create_text(75,28,anchor="w",text="MISSION CONTROL",fill="#F9B44C",font=("Arial",9,"bold"))
    rocket=canvas.create_text(120,120,text="🚀",font=("Arial",42))
    word=canvas.create_text(470,84,text="READY?",fill="white",font=("Arial",30,"bold"))
    sub=canvas.create_text(470,127,text="PRESS LAUNCH TO BEGIN",fill="#BBD8F0",font=("Arial",10,"bold"))
    hud=tk.Frame(parent,bg="#F0F7FF");hud.pack(fill="x",pady=8)
    score=tk.Label(hud,text="⭐ 0",font=("Arial",14,"bold"),fg=ORANGE,bg="#F0F7FF");score.pack(side="left",padx=8)
    time_label=tk.Label(hud,text="⏱ 45s",font=("Arial",14,"bold"),fg=BLUE,bg="#F0F7FF");time_label.pack(side="left",padx=18)
    streak=tk.Label(hud,text="🔥 Streak 0",font=("Arial",14,"bold"),fg=GREEN,bg="#F0F7FF");streak.pack(side="left",padx=18)
    inp=tk.Entry(parent,font=("Arial",18,"bold"),justify="center",width=24,relief="solid",bd=1);inp.pack(pady=7)
    msg=tk.Label(parent,text="Words get longer as your streak grows. Correct spelling = points + rocket boost!",bg="#F0F7FF",fg=INK,font=("Arial",10));msg.pack()
    state={"run":False,"score":0,"streak":0,"left":45,"word":"","y":120,"dir":1}
    def next_word():
      pool=WORDS if state["streak"]<4 else WORDS+["KEYBOARD","EDUCATION","BUTTERFLY","NOTEBOOK","CHALLENGE"]
      state["word"]=random.choice(pool);canvas.itemconfig(word,text=state["word"]);inp.delete(0,"end");inp.focus_set()
    def animate():
      if not state["run"] or not canvas.winfo_exists():return
      state["y"]+=state["dir"]*2
      if state["y"]<105 or state["y"]>135:state["dir"]*=-1
      canvas.coords(rocket,120,state["y"])
      self.root.after(33,animate)
    def tick():
      if not state["run"]:return
      state["left"]-=1;time_label.config(text="⏱ %ds"%state["left"])
      if state["left"]<=0:
        state["run"]=False;canvas.itemconfig(sub,text="MISSION COMPLETE  •  SCORE %d"%state["score"]);msg.config(text="Great mission! Try again to beat your score.")
        self.save_result(self.code,self.name,"Word Rocket","English",45,state["score"],0,state["score"],0,state["score"]);return
      self.root.after(1000,tick)
    def start():
      state.update(run=True,score=0,streak=0,left=45,y=120,dir=1);score.config(text="⭐ 0");streak.config(text="🔥 Streak 0");time_label.config(text="⏱ 45s");canvas.itemconfig(sub,text="TYPE THE WORD TO POWER UP!");next_word();animate();tick()
    def check(event=None):
      if state["run"] and inp.get().strip().upper()==state["word"]:
        state["score"]+=10+min(20,state["streak"]*2);state["streak"]+=1
        score.config(text="⭐ %d"%state["score"]);streak.config(text="🔥 Streak %d"%state["streak"])
        canvas.itemconfig(sub,text="BOOST! +%d POINTS"%(10+min(20,(state["streak"]-1)*2)));next_word()
      elif state["run"] and len(inp.get())>=len(state["word"]):state["streak"]=0;streak.config(text="🔥 Streak 0");msg.config(text="Not quite — check the word and try again.")
    inp.bind("<Return>",check)
    tk.Button(parent,text="🚀  LAUNCH MISSION",command=start,bg=ORANGE,fg="white",activebackground="#D97900",relief="flat",font=("Arial",10,"bold"),padx=18,pady=9,cursor="hand2").pack(pady=9)
 def falling_game(self,parent):
    tk.Label(parent,text="FALLING WORDS",font=("Arial",21,"bold"),fg=NAVY,bg="#FFF5E8").pack(anchor="w")
    tk.Label(parent,text="Catch the falling word: type it before it reaches the bottom!",fg="#80684D",bg="#FFF5E8").pack(anchor="w",pady=(2,8))
    canvas=tk.Canvas(parent,height=245,bg="#142E4B",highlightthickness=0);canvas.pack(fill="both",expand=True,pady=5)
    canvas.create_text(18,15,anchor="nw",text="WORD CATCHER",fill="#FFD18B",font=("Arial",9,"bold"))
    self.animate_ambient(canvas, 30, ("#F6B65A", "#FFFFFF", "#8CC8F2"))
    target=canvas.create_text(380,42,text="READY?",fill="white",font=("Arial",22,"bold"))
    inp=tk.Entry(parent,font=("Arial",17,"bold"),justify="center",width=24);inp.pack(pady=7)
    hud=tk.Frame(parent,bg="#FFF5E8");hud.pack(fill="x")
    score=tk.Label(hud,text="⭐ 0",bg="#FFF5E8",fg=ORANGE,font=("Arial",13,"bold"));score.pack(side="left",padx=5)
    lives=tk.Label(hud,text="❤️ ❤️ ❤️",bg="#FFF5E8",fg=RED,font=("Arial",13,"bold"));lives.pack(side="left",padx=18)
    clock=tk.Label(hud,text="⏱ 45s",bg="#FFF5E8",fg=BLUE,font=("Arial",13,"bold"));clock.pack(side="left",padx=18)
    msg=tk.Label(parent,text="Press START. Each missed word costs one heart.",bg="#FFF5E8",fg=INK);msg.pack(pady=4)
    st={"run":False,"score":0,"lives":3,"left":45,"word":"","y":42,"speed":2.2,"job":None}
    def new_word():
      st["word"]=random.choice(WORDS+(["KEYBOARD","RAINBOW","COMPUTER","PRACTICE"] if st["score"]>20 else []));st["y"]=35
      canvas.coords(target,random.randint(130,canvas.winfo_width()-130 if canvas.winfo_width()>300 else 450),st["y"]);canvas.itemconfig(target,text=st["word"])
      inp.delete(0,"end")
    def lose_life():
      st["lives"]-=1;lives.config(text="❤️ "*st["lives"]+"♡ "*(3-st["lives"]))
      if st["lives"]<=0:finish()
      else:new_word()
    def frame():
      if not st["run"]:return
      st["y"]+=st["speed"];canvas.coords(target,canvas.coords(target)[0],st["y"])
      if st["y"]>225:lose_life()
      if st["run"]:st["job"]=self.root.after(33,frame)
    def tick():
      if not st["run"]:return
      st["left"]-=1;clock.config(text="⏱ %ds"%st["left"])
      if st["left"]<=0:finish()
      else:self.root.after(1000,tick)
    def finish():
      if not st["run"]:return
      st["run"]=False
      if st["job"]:self.root.after_cancel(st["job"]);st["job"]=None
      msg.config(text="GAME OVER  •  Final score: %d"%st["score"]);canvas.itemconfig(target,text="🏆 %d"%st["score"])
      self.save_result(self.code,self.name,"Falling Words","English",45,st["score"],0,st["score"],3-st["lives"],st["score"])
    def start():
      st.update(run=True,score=0,lives=3,left=45,speed=2.2);score.config(text="⭐ 0");lives.config(text="❤️ ❤️ ❤️");clock.config(text="⏱ 45s");new_word();inp.focus_set();frame();tick()
    def check(event=None):
      if st["run"] and inp.get().strip().upper()==st["word"]:
        st["score"]+=10;st["speed"]=min(5.8,2.2+st["score"]//50*.35);score.config(text="⭐ %d"%st["score"]);msg.config(text="Nice catch! The next word is faster.");new_word()
    inp.bind("<Return>",check)
    tk.Button(parent,text="▶  START WORD CATCHER",command=start,bg=ORANGE,fg="white",relief="flat",font=("Arial",10,"bold"),padx=16,pady=8).pack(pady=7)
 def alphabet_game(self,parent):
    tk.Label(parent,text="ALPHABET SPRINT",font=("Arial",21,"bold"),fg=NAVY,bg="#F0FAF4").pack(anchor="w")
    tk.Label(parent,text="Complete the alphabet mission. Mistakes cost seconds — stay focused!",fg="#557563",bg="#F0FAF4").pack(anchor="w",pady=(2,8))
    board=tk.Canvas(parent,height=125,bg="#174A3A",highlightthickness=0);board.pack(fill="x",pady=5)
    board.create_text(20,18,anchor="nw",text="KEYBOARD QUEST",fill="#BFE8CE",font=("Arial",9,"bold"))
    self.animate_ambient(board, 20, ("#BFE8CE", "#FFFFFF", "#F28C00"))
    prompt=board.create_text(400,72,text="A",fill="white",font=("Arial",43,"bold"))
    inp=tk.Entry(parent,font=("Arial",18,"bold"),justify="center",width=8);inp.pack(pady=10)
    progress=ttk.Progressbar(parent,maximum=26,length=440,mode="determinate");progress.pack(pady=5)
    msg=tk.Label(parent,text="Press START, then type A to Z in order.",bg="#F0FAF4",fg=INK);msg.pack(pady=5)
    st={"i":0,"run":False,"start":0,"mistakes":0}
    def start():st.update(i=0,run=True,start=time.time(),mistakes=0);prompt and board.itemconfig(prompt,text="A");progress["value"]=0;inp.delete(0,"end");inp.focus_set();msg.config(text="Go! Type the highlighted letter.")
    def check(event=None):
      if not st["run"]:return
      val=inp.get().strip().upper();expected=chr(65+st["i"])
      if not val:return
      inp.delete(0,"end")
      if val==expected:
        st["i"]+=1;progress["value"]=st["i"]
        if st["i"]>=26:
          st["run"]=False;elapsed=time.time()-st["start"];board.itemconfig(prompt,text="🏆");msg.config(text="MISSION COMPLETE in %.1fs  •  Mistakes: %d"%(elapsed,st["mistakes"]));self.save_result(self.code,self.name,"Alphabet Sprint","English",int(elapsed),26/max(.01,elapsed/60),100*26/max(26,26+st["mistakes"]),26,st["mistakes"],26+st["mistakes"])
        else:board.itemconfig(prompt,text=chr(65+st["i"]))
      else:st["mistakes"]+=1;msg.config(text="Try again — look for %s"%expected)
    inp.bind("<KeyRelease>",check)
    tk.Button(parent,text="▶  START ALPHABET SPRINT",command=start,bg=GREEN,fg="white",relief="flat",font=("Arial",10,"bold"),padx=16,pady=8).pack(pady=7)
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
