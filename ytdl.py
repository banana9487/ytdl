import os
import sys
import argparse as ap
import re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor as TPE, as_completed as asc
from typing import List

try:
    from pytubefix import YouTube as YT
except ImportError:
    print("安裝 pytubefix...")
    os.system(f"{sys.executable} -m pip install pytubefix")
    from pytubefix import YouTube as YT

from tqdm import tqdm

class YTDL:
    def __init__(self, o: str = "./dls"):
        self.d = Path(o)
        self.d.mkdir(parents=True, exist_ok=True)
        
    def cln_nm(self, fn: str) -> str:
        return re.sub(r'[<>:"/\\|?*]', '', fn)
    
    def gt_inf(self, u: str) -> YT:
        try:
            return YT(u, on_progress_callback=self.on_prg)
        except Exception as e:
            print(f"錯誤: {e}")
            return None
    
    def on_prg(self, st, chk, rem):
        if hasattr(st, 'pbar'):
            st.pbar.update(len(chk))
    
    def shw_st(self, yt: YT):
        print(f"\n標題: {yt.title}\n頻道: {yt.author}\n長度: {yt.length//60}:{yt.length%60:02d}\n觀看: {yt.views:,}\n")
        
        print("="*60 + "\n視訊:\n" + "="*60)
        for i, s in enumerate(yt.streams.filter(progressive=False, type='video').order_by('resolution').desc(), 1):
            mb = s.filesize / 1048576 if s.filesize else 0
            print(f"{i:<4}{s.resolution:<10}{getattr(s, 'fps', 'N/A'):<6}{s.video_codec:<12}{mb:.2f} MB")
        
        print("\n" + "="*60 + "\n音訊:\n" + "="*60)
        for i, s in enumerate(yt.streams.filter(only_audio=True).order_by('abr').desc(), 1):
            mb = s.filesize / 1048576 if s.filesize else 0
            print(f"{i:<4}{s.abr or 'N/A':<10}{s.audio_codec:<12}{mb:.2f} MB")
        
        print("\n" + "="*60 + "\n漸進式 (影+音):\n" + "="*60)
        for i, s in enumerate(yt.streams.filter(progressive=True).order_by('resolution').desc(), 1):
            mb = s.filesize / 1048576 if s.filesize else 0
            print(f"{i:<4}{s.resolution:<10}{s.video_codec:<12}{mb:.2f} MB")
    
    def dl_st(self, st, fn: str = None):
        try:
            st.pbar = tqdm(total=st.filesize, unit='B', unit_scale=True, desc=f"下載 {st.resolution or st.abr}", ncols=80)
            outf = st.download(output_path=str(self.d), filename=fn)
            st.pbar.close()
            return outf
        except Exception as e:
            if hasattr(st, 'pbar'): st.pbar.close()
            print(f"失敗: {e}")
            return None
    
    def dl_spt(self, yt: YT, vid: int, aid: int):
        print("\n下載影音...")
        vst = yt.streams.get_by_itag(vid)
        ast = yt.streams.get_by_itag(aid)
        
        if not vst or not ast: return None
        
        with TPE(2) as exe:
            ttl = self.cln_nm(yt.title)
            vfut = exe.submit(self.dl_st, vst, f"{ttl}_v.mp4")
            afut = exe.submit(self.dl_st, ast, f"{ttl}_a.mp4")
            vf, af = vfut.result(), afut.result()
        
        if vf and af:
            print("\n合併中...")
            outf = self.merge(vf, af, ttl)
            try: os.remove(vf); os.remove(af)
            except: pass
            return outf
        return None
    
    def merge(self, vf: str, af: str, nm: str):
        import subprocess as sp
        outf = self.d / f"{nm}_merge.mp4"
        cmd = ['ffmpeg', '-i', vf, '-i', af, '-c:v', 'copy', '-c:a', 'aac', '-strict', 'experimental', '-y', str(outf)]
        try:
            r = sp.run(cmd, stdout=sp.PIPE, stderr=sp.PIPE)
            return str(outf) if r.returncode == 0 else vf
        except:
            print("需安裝 ffmpeg")
            return vf
    
    def dl_bst(self, u: str, a_only: bool = False):
        yt = self.gt_inf(u)
        if not yt: return None
        
        ttl = self.cln_nm(yt.title)
        if a_only:
            st = yt.streams.filter(only_audio=True).order_by('abr').desc().first()
            return self.dl_st(st, f"{ttl}.mp3")
        
        vst = yt.streams.filter(progressive=False, type='video').order_by('resolution').desc().first()
        ast = yt.streams.filter(only_audio=True).order_by('abr').desc().first()
        
        if vst and ast: return self.dl_spt(yt, vst.itag, ast.itag)
        
        st = yt.streams.filter(progressive=True).order_by('resolution').desc().first()
        return self.dl_st(st, f"{ttl}.mp4")
    
    def dl_int(self, u: str):
        yt = self.gt_inf(u)
        if not yt: return None
        
        self.shw_st(yt)
        print("\n1.最高畫質\n2.最高音質\n3.自訂畫質\n4.自訂音質\n5.漸進式(影+音)")
        c = input("選擇(1-5): ").strip()
        
        ttl = self.cln_nm(yt.title)
        if c == '1': return self.dl_bst(u)
        if c == '2': return self.dl_bst(u, True)
        if c == '3':
            vsts = yt.streams.filter(progressive=False, type='video').order_by('resolution').desc()
            for i, s in enumerate(vsts, 1): print(f"{i}. {s.resolution}")
            vid = vsts[int(input("視訊編號: ")) - 1].itag
            
            asts = yt.streams.filter(only_audio=True).order_by('abr').desc()
            for i, s in enumerate(asts, 1): print(f"{i}. {s.abr}")
            aid = asts[int(input("音訊編號: ")) - 1].itag
            
            return self.dl_spt(yt, vid, aid)
        if c == '4':
            sts = yt.streams.filter(only_audio=True).order_by('abr').desc()
            for i, s in enumerate(sts, 1): print(f"{i}. {s.abr}")
            return self.dl_st(sts[int(input("編號: ")) - 1], f"{ttl}.mp3")
        if c == '5':
            sts = yt.streams.filter(progressive=True).order_by('resolution').desc()
            for i, s in enumerate(sts, 1): print(f"{i}. {s.resolution}")
            return self.dl_st(sts[int(input("編號: ")) - 1], f"{ttl}.mp4")
    
    def dl_bat(self, urls: List[str], a_only: bool = False, wkr: int = 3):
        print(f"\n批次下載 {len(urls)} 個...")
        with TPE(wkr) as exe:
            futs = {exe.submit(self.dl_bst, u, a_only): u for u in urls}
            for f in asc(futs):
                u = futs[f]
                try: print(f"完成: {u}" if f.result() else f"失敗: {u}")
                except Exception as e: print(f"錯誤 ({u}): {e}")

def main():
    p = ap.ArgumentParser(description='YTDL')
    p.add_argument('-u', dest='u', help='網址')
    p.add_argument('-f', dest='f', help='清單檔')
    p.add_argument('-o', dest='o', default='./dls', help='路徑')
    p.add_argument('-a', dest='a', action='store_true', help='僅音訊')
    p.add_argument('-i', dest='i', action='store_true', help='互動')
    p.add_argument('-w', dest='w', type=int, default=3, help='緒數')
    
    a = p.parse_args()
    dl = YTDL(a.o)
    
    if a.f:
        with open(a.f, 'r', encoding='utf-8') as f:
            us = [l.strip() for l in f if l.strip()]
        dl.dl_bat(us, a.a, a.w)
    elif a.u:
        if a.i: dl.dl_int(a.u)
        else: print(f"\n完成: {res}" if (res := dl.dl_bst(a.u, a.a)) else "\n失敗")
    else:
        p.print_help()

if __name__ == "__main__":
    main()