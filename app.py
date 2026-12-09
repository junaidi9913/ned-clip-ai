import os, re, json, uuid, subprocess
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from faster_whisper import WhisperModel

ROOT=Path(__file__).parent
TMP=ROOT/"tmp"; OUT=ROOT/"static"/"clips"
TMP.mkdir(exist_ok=True); OUT.mkdir(parents=True,exist_ok=True)
app=FastAPI(title="NED CLIP AI")
allowed_origins=[x.strip() for x in os.getenv("CORS_ORIGINS","https://junaidi9913.github.io,http://localhost:8000,http://127.0.0.1:8000").split(",") if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=allowed_origins,allow_methods=["GET","POST"],allow_headers=["*"])
app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")

@app.get("/health")
def health(): return {"status":"ok","app":"NED CLIP AI"}

@app.get("/")
def home():
    from fastapi.responses import FileResponse
    return FileResponse(ROOT/"static"/"index.html")

def ffmpeg(args):
    p=subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y"]+args,capture_output=True,text=True)
    if p.returncode: raise RuntimeError((p.stderr or "FFmpeg error")[-1200:])

def score_text(text, priorities):
    t=text.lower()
    terms={"hook":["pernahkah","bayangkan","ternyata","tahukah","apa jadinya","bagaimana jika","inilah"],"conflict":["masalah","tetapi","namun","gagal","kehilangan","berbeda","melawan","konflik","sayangnya"],"reveal":["rahasia","fakta","ternyata","terungkap","mengejutkan","tidak disangka","penyebab"],"payoff":["akhirnya","kesimpulannya","itulah","berhasil","jawabannya","sebab itulah"]}
    score=min(len(re.findall(r"\w+",t))/22,4)
    for p in priorities: score += sum(1.7 for term in terms.get(p,[]) if term in t)
    if "?" in text: score+=0.7
    if len(text)>180: score+=0.5
    return score

@app.post("/api/analyze")
async def analyze(youtube_url:str=Form(...), video:UploadFile=File(...), language:str=Form("id"), max_clips:int=Form(10), duration:str=Form("30,60"), priorities:str=Form("[]")):
    if not re.match(r"^https?://(www\.)?(youtube\.com|youtu\.be)/",youtube_url): raise HTTPException(400,"Tautan YouTube tidak valid.")
    if not video.filename.lower().endswith((".mp4",".mov",".mkv",".webm",".m4v")): raise HTTPException(400,"Format video belum didukung.")
    try: lo,hi=[int(x) for x in duration.split(",")]
    except: raise HTTPException(400,"Rentang durasi tidak valid.")
    if not (15<=lo<=hi<=300 and 1<=max_clips<=30): raise HTTPException(400,"Pengaturan klip tidak valid.")
    try: pr=json.loads(priorities)
    except: pr=["hook","conflict","reveal","payoff"]
    job=uuid.uuid4().hex; src=TMP/(job+Path(video.filename).suffix.lower()); wav=TMP/(job+".wav")
    try:
        size=0
        with src.open("wb") as f:
            while chunk:=await video.read(1024*1024):
                size+=len(chunk)
                if size>1_500_000_000: raise HTTPException(413,"File terlalu besar (maksimum starter 1.5 GB).")
                f.write(chunk)
        ffmpeg(["-i",str(src),"-vn","-ac","1","-ar","16000",str(wav)])
        model=WhisperModel(os.getenv("WHISPER_MODEL","base"),device="cpu",compute_type="int8")
        lang=None if language=="auto" else language
        segs,_=model.transcribe(str(wav),language=lang,vad_filter=True,word_timestamps=False)
        rows=[s for s in segs if s.text.strip()]
        candidates=[]
        for i,s in enumerate(rows):
            start=s.start; end=start; parts=[]
            for t in rows[i:]:
                if t.end-start>hi: break
                end=t.end; parts.append(t.text.strip())
                if end-start>=lo:
                    txt=" ".join(parts); candidates.append((score_text(txt,pr),start,end,txt)); break
        candidates.sort(reverse=True); chosen=[]
        for c in candidates:
            if all(c[2]<=x[1] or c[1]>=x[2] for x in chosen): chosen.append(c)
            if len(chosen)>=max_clips: break
        if not chosen: raise RuntimeError("Belum ada segmen cukup panjang untuk durasi tersebut.")
        result=[]
        for n,(_,start,end,txt) in enumerate(sorted(chosen,key=lambda x:x[1]),1):
            name=f"{job}_{n}.mp4"; dest=OUT/name
            srt=TMP/f"{job}_{n}.srt"
            def stamp(v):
                ms=int(v*1000); h=ms//3600000; m=(ms%3600000)//60000; sec=(ms%60000)//1000; milli=ms%1000
                return f"{h:02}:{m:02}:{sec:02},{milli:03}"
            srt.write_text(f"1\n{stamp(0)} --> {stamp(end-start)}\n{txt}\n",encoding="utf-8")
            ffmpeg(["-ss",str(start),"-i",str(src),"-t",str(end-start),"-vf",f"scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,subtitles={srt.as_posix()}:force_style='FontSize=18,Outline=2,Alignment=2'","-c:v","libx264","-preset","veryfast","-c:a","aac","-movflags","+faststart",str(dest)])
            result.append({"title":txt[:100],"start":f"{start:.1f}s","end":f"{end:.1f}s","url":f"/static/clips/{name}"})
        return {"message":f"Selesai: {len(result)} klip dibuat. Pemilihan momen memakai skor transkrip dan kata kunci; periksa hasilnya sebelum dipublikasikan.","clips":result}
    except HTTPException: raise
    except Exception as e: raise HTTPException(500,f"Proses gagal: {e}")
    finally:
        for p in (src,wav):
            if p.exists(): p.unlink()
