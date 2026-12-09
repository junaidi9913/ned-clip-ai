"""Lightweight transcript-based clip candidate ranking for NED Clip AI."""
import re
HOOK_WORDS = {"lucu","haha","hahaha","serius","ternyata","gila","astaga","wow","kenapa","bagaimana","rahasia","jangan","salah","benar","mengejutkan","unik","aneh","bahaya","penting","percaya","impossible","amazing","funny","secret","why","how","wait","what"}
REACTION_WORDS = {"haha","hahaha","waduh","aduh","loh","lho","kok","wow"}
FILLER_WORDS = {"eee","em","anu","jadi","nah","oke","okay","ya","kan"}
def rank_clip_candidates(segments, target_seconds=35, max_candidates=5):
    clean=[]
    for item in segments:
        text=re.sub(r"\s+"," ",str(item.get("text",""))).strip()
        start,end=float(item.get("start",0)),float(item.get("end",0))
        if text and start>=0 and end>start: clean.append({"start":start,"end":end,"text":text})
    candidates=[]
    for first in range(len(clean)):
        start=clean[first]["start"]; last=first
        while last+1<len(clean) and clean[last+1]["end"]-start<=target_seconds: last+=1
        window=clean[first:last+1]
        if not window: continue
        end=window[-1]["end"]
        if end-start<min(12,target_seconds*.45): continue
        text=" ".join(x["text"] for x in window)
        words=re.findall(r"\w+",text.lower())
        if len(words)<12: continue
        unique_ratio=len(set(words))/max(len(words),1)
        hooks=sum(w in HOOK_WORDS for w in words)
        reactions=sum(w in REACTION_WORDS for w in words)
        filler=sum(w in FILLER_WORDS for w in words)
        density=min(len(words)/max((end-start)/60,.1),180)/180
        score=round(min(100,38+hooks*5+reactions*3+unique_ratio*12+density*12-filler*1.5))
        candidates.append({"start":round(start,2),"end":round(end,2),"duration":round(end-start,2),"score":score,"reason":"Kepadatan percakapan, variasi kata, dan kata pemancing perhatian.","transcript":text[:1200]})
    candidates.sort(key=lambda x:x["score"],reverse=True)
    selected=[]
    for item in candidates:
        if all(item["end"]<=x["start"] or item["start"]>=x["end"] for x in selected): selected.append(item)
        if len(selected)>=max_candidates: break
    return selected
