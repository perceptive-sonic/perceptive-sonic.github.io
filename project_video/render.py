"""Render the project film from source footage and the paper's original diagram.

All footage runs at its original speed. Only titles, layouts, and diagram layers
are animated. Run with --preview to create a contact sheet before rendering.
"""
import argparse
from functools import lru_cache
import json
import math
from pathlib import Path
import shutil
import subprocess
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
SITE = BASE.parent
W, H = 1920, 1080
BG = '#F7FAF9'
INK = '#203342'
MUTED = '#657482'
TEAL = '#187C70'
BLUE = '#3974A1'
ORANGE = '#BD6C29'
PURPLE = '#8962A6'
HAIR = '#DCE4E8'
FPS = 30
cv2.setNumThreads(2)


def ease(value):
    value = min(1.0, max(0.0, value))
    return 1-(1-value)**3


def appear(t, delay=0.0, duration=0.8):
    return ease((t-delay)/duration)


@lru_cache(maxsize=90)
def font(size, weight=400, display=False):
    name = 'inter-tight-latin.ttf' if display else 'inter-latin.ttf'
    result = ImageFont.truetype(str(SITE/'assets/fonts'/name), size)
    axes = result.get_variation_axes()
    values = [a['default'] for a in axes]
    for i, axis in enumerate(axes):
        if axis['name'] == b'Weight':
            values[i] = weight
    result.set_variation_by_axes(values)
    return result


def text(im, value, xy, size=36, fill=INK, weight=400, display=False, spacing=1.14):
    x,y = xy
    draw = ImageDraw.Draw(im)
    for line in value.split('\n'):
        draw.text((round(x),round(y)), line, font=font(size,weight,display), fill=fill, anchor='lt')
        y += size*spacing


def animated_text(im, value, xy, t, delay=0, size=64, fill=INK, weight=600):
    alpha = appear(t,delay)
    if alpha <= 0:
        return
    layer = Image.new('RGBA',(W,H))
    text(layer,value,(xy[0],xy[1]+18*(1-alpha)),size,fill,weight,True)
    layer.putalpha(layer.getchannel('A').point(lambda a:round(a*alpha)))
    im.paste(layer,(0,0),layer)


def paragraph(im, value, xy, width=580, size=31, fill=MUTED):
    words=value.split();lines=[];line='';draw=ImageDraw.Draw(im)
    for word in words:
        candidate=(line+' '+word).strip()
        if draw.textlength(candidate,font=font(size))>width and line:
            lines.append(line);line=word
        else:line=candidate
    if line:lines.append(line)
    text(im,'\n'.join(lines),xy,size,fill,spacing=1.45)


def rounded(im,box,fill='#FFFFFF',radius=24,outline=HAIR,width=1):
    ImageDraw.Draw(im).rounded_rectangle(tuple(round(x) for x in box),radius=radius,fill=fill,outline=outline,width=width)


def paste_opacity(im, overlay, xy, opacity=1):
    if opacity<=0:return
    if opacity>=1:im.paste(overlay,tuple(round(v) for v in xy));return
    x,y=map(round,xy)
    underlying=im.crop((x,y,x+overlay.width,y+overlay.height))
    im.paste(Image.blend(underlying.convert('RGB'),overlay.convert('RGB'),opacity),(x,y))


def fit(image,width,height):
    ratio=min(width/image.width,height/image.height)
    return image.resize((round(image.width*ratio),round(image.height*ratio)),Image.Resampling.LANCZOS)


def masked_paste(im,image,xy,radius=24,opacity=1):
    image=image.convert('RGB');x,y=map(round,xy)
    mask=Image.new('L',image.size);ImageDraw.Draw(mask).rounded_rectangle((0,0,image.width,image.height),radius,fill=round(255*opacity))
    im.paste(image,(x,y),mask)


class Clip:
    def __init__(self,path):
        self.path=path;self.cap=cv2.VideoCapture(str(path))
        if not self.cap.isOpened():raise RuntimeError(f'Cannot open {path}')
        self.fps=self.cap.get(cv2.CAP_PROP_FPS)
        self.count=round(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.duration=self.count/self.fps;self.index=-1;self.frame=None

    def at(self,t,width,height,zoom=1.0,focus_y=0.5):
        index=min(self.count-1,max(0,int((t%self.duration)*self.fps)))
        if index<self.index or index>self.index+5:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES,index);self.index=index-1
        while self.index<index:
            ok,frame=self.cap.read()
            if not ok:raise RuntimeError(f'Cannot decode {self.path} at {index}')
            self.frame=frame;self.index+=1
        if self.frame is None:
            ok,self.frame=self.cap.read();self.index=0
            if not ok:raise RuntimeError(self.path)
        frame=self.frame;fh,fw=frame.shape[:2]
        ratio=width/height
        ch=min(fh,fw/ratio)/zoom;cw=ch*ratio
        cx=fw/2;cy=min(fh-ch/2,max(ch/2,fh*focus_y))
        x0=max(0,min(fw-round(cw),round(cx-cw/2)))
        y0=max(0,min(fh-round(ch),round(cy-ch/2)))
        crop=frame[y0:y0+round(ch),x0:x0+round(cw)]
        resized=cv2.resize(crop,(width,height),interpolation=cv2.INTER_AREA)
        return Image.fromarray(cv2.cvtColor(resized,cv2.COLOR_BGR2RGB))


class Film:
    def __init__(self,timeline):
        self.timeline=timeline;self.clips={}
        self.diagram=Image.open(BASE/'cache/method.png').convert('RGB')
        self.contact=Image.open(BASE/'cache/contact.png').convert('RGB')
        self.clearance=Image.open(BASE/'cache/clearance.png').convert('RGB')
        self.sim_dir=ROOT/'policy/student/videos/G1_motions'
        self.walk_prefix='1.3.Basic_Gait_Category__1.3.1.Normal_Walking__BG_Normal_Walking_00621_L5_'

    def clip(self,name,t,width,height,zoom=1,focus_y=.5):
        path=Path(name)
        if not path.is_absolute():path=SITE/'assets/videos'/name
        if str(path) not in self.clips:self.clips[str(path)]=Clip(path)
        return self.clips[str(path)].at(t,width,height,zoom,focus_y)

    @lru_cache(maxsize=32)
    def panel(self,name,width):
        # Coordinates refer to the paper's 2400 x 935 overview export.
        boxes={'prior':(0,0,451,892),'teacher':(480,76,1975,555),
               'student':(480,76,1975,891),'execution':(2005,0,2400,892),
               'full':(0,0,2400,935)}
        scale=self.diagram.width/2400
        image=self.diagram.crop(tuple(round(v*scale) for v in boxes[name]))
        return image.resize((width,round(image.height*width/image.width)),Image.Resampling.LANCZOS)

    def header(self,im,scene,t,title=None,size=64):
        text(im,'Perceptive SONIC',(96,48),22,INK,600,True)
        text(im,f"{scene['number']:02d} / {len(self.timeline['scenes']):02d}",(1710,52),18,MUTED)
        animated_text(im,scene['chapter'],(96,106),t,size=21,fill=TEAL,weight=500)
        animated_text(im,title or scene['title'],(96,152),t,.08,size)

    def video(self,im,name,t,box,delay=0,zoom=1,focus_y=.5):
        x,y,width,height=box;alpha=appear(t,delay)
        frame=self.clip(name,t,width,height,zoom,focus_y)
        masked_paste(im,frame,(x,y+12*(1-alpha)),22,alpha)

    def reveal(self,image,t,regions):
        result=Image.blend(Image.new('RGB',image.size,'white'),image,.12)
        for box,delay in regions:
            alpha=appear(t,delay,1.05)
            box=tuple(round(v) for v in box)
            result.paste(Image.blend(result.crop(box),image.crop(box),alpha),box[:2])
        return result

    @staticmethod
    def cues(scene):
        return [cue['scene_time'] for cue in scene.get('cues',[])] or [0.65,4,8]

    def opening(self,im,scene,t):
        text(im,'PERCEPTIVE SONIC',(96,112),25,TEAL,600)
        animated_text(im,'Keep the prior.',(96,248),t,.2,82)
        animated_text(im,'Learn the\ncorrection.',(96,351),t,.48,82,TEAL)
        paragraph(im,'Terrain-aware residual adaptation of a frozen behavior foundation model.',(100,620),650,32)
        self.video(im,'vr-stone-up.mp4',t,(850,165,974,548),.35)
        text(im,'UNITREE G1  /  REAL-WORLD DEPLOYMENT',(860,742),19,MUTED,500)
        text(im,'OPPO Research Institute · SUSTech · Shandong University',(100,858),23,MUTED)

    def idea(self,im,scene,t):
        self.header(im,scene,t,size=61)
        self.video(im,self.sim_dir/(self.walk_prefix+'flat.mp4'),t+5,(104,365,820,461),.25,1.15,.62)
        self.video(im,'planner-stone-up.mp4',t,(996,365,820,461),.6)
        text(im,'FLAT-GROUND MOTION PRIOR',(112,849),22,BLUE,600)
        text(im,'TERRAIN-ADAPTED EXECUTION',(1004,849),22,TEAL,600)
        text(im,'Simulation · Normal walking',(112,884),21,MUTED)
        text(im,'Real robot · SONIC Planner',(1004,884),21,MUTED)
        draw=ImageDraw.Draw(im);draw.line((948,565,973,565),fill=ORANGE,width=4)
        draw.polygon([(973,565),(962,557),(962,573)],fill=ORANGE)

    def prior(self,im,scene,t):
        self.header(im,scene,t)
        image=self.panel('prior',350);s=350/451
        faded=self.reveal(image,t,[((0,0,259*s,image.height),.35),((259*s,0,image.width,image.height),1.6)])
        paste_opacity(im,faded,(156,234),appear(t,.15))
        animated_text(im,'Frozen SONIC',(680,328),t,1.3,72,BLUE)
        paragraph(im,'A terrain-independent motion reference.\nA reusable whole-body action prior.',(685,448),920,35)
        rounded(im,(680,635,1720,802),'#EDF4FA',22,'#D5E2EC')
        text(im,'BASE ACTION',(720,666),22,BLUE,600)
        text(im,'a₀',(720,709),68,BLUE,600,True)
        paragraph(im,'Reference features and proprioceptive history also condition the residual policy.',(890,675),760,29)

    def teacher(self,im,scene,t):
        self.header(im,scene,t)
        image=self.panel('teacher',1728);s=image.width/1495
        cue=self.cues(scene)
        regions=[((0,0,600*s,265*s),cue[0]),((0,265*s,600*s,image.height),cue[1]),
                 ((600*s,0,970*s,image.height),cue[1]+1.0),((970*s,0,image.width,image.height),cue[2])]
        paste_opacity(im,self.reveal(image,t,regions),(96,287),appear(t,.1))
        labels=[('Height scan + foot queries',TEAL),('Gated cross-attention',TEAL),('Residual correction',ORANGE)]
        for i,(value,color) in enumerate(labels):
            animated_text(im,value,(110+i*590,875),t,cue[min(i,len(cue)-1)],28,color,500)

    def objective(self,im,scene,t):
        self.header(im,scene,t,'Better contact. Better clearance.',61)
        for image,box,label,delay in [
            (self.contact,(120,286,800,555),'Reference-consistent contact',.3),
            (self.clearance,(1000,286,800,555),'Prospective swept clearance',self.cues(scene)[1])]:
            x,y,width,height=box;alpha=appear(t,delay)
            rounded(im,(x,y,x+width,y+height),'white')
            content=fit(image,width-42,height-44)
            paste_opacity(im,content,(x+(width-content.width)/2,y+(height-content.height)/2),alpha)
            animated_text(im,label,(x+12,866),t,delay,29,TEAL,500)

    def student(self,im,scene,t):
        self.header(im,scene,t,'Distill actions and spatial tokens.',62)
        image=self.panel('student',1280);s=1280/1495
        lower=489*s
        result=Image.blend(Image.new('RGB',image.size,'white'),image,.12)
        teacher=(0,0,image.width,round(lower));student=(0,round(lower),image.width,image.height)
        result.paste(Image.blend(result.crop(teacher),image.crop(teacher),appear(t,.1)*.72),teacher[:2])
        result.paste(Image.blend(result.crop(student),image.crop(student),appear(t,1.8)),student[:2])
        paste_opacity(im,result,(320,240),appear(t,.1))
        # The original dashed supervision paths become prominent after the student enters.
        alpha=appear(t,3.0)
        for source_x in [1017,1902]:
            x=320+(source_x-480)*s
            y0=240+(315-76)*s;y1=240+(785-76)*s
            layer=Image.new('RGBA',(W,H));d=ImageDraw.Draw(layer)
            for y in range(round(y0),round(y1),20):d.line((x,y,x,min(y+10,y1)),fill=PURPLE,width=4)
            layer.putalpha(layer.getchannel('A').point(lambda a:round(a*alpha)))
            im.paste(layer,(0,0),layer)

    def execution(self,im,scene,t):
        self.header(im,scene,t)
        animated_text(im,'a =',(120,437),t,.25,112,INK)
        animated_text(im,'a₀',(410,437),t,.5,112,BLUE)
        animated_text(im,'+',(620,437),t,1.1,112,MUTED)
        animated_text(im,'Δa',(790,437),t,1.65,112,ORANGE)
        text(im,'FROZEN PRIOR',(420,592),22,BLUE,600)
        text(im,'PERCEPTIVE RESIDUAL',(794,592),22,ORANGE,600)
        image=self.panel('execution',306)
        paste_opacity(im,image,(1450,223),appear(t,2.2))
        paragraph(im,'A 29-joint correction, added in the original action space.',(126,704),990,34)
        complete=appear(t,self.cues(scene)[1]+.6,1.3)
        if complete>0:
            full=Image.new('RGB',(W,H),BG)
            self.header(full,scene,t,'One frozen prior. One perceptive residual.',59)
            overview=self.panel('full',1728)
            full.paste(overview,(96,250))
            im.paste(Image.blend(im,full,complete))

    def simulation(self,im,scene,t):
        self.header(im,scene,t)
        terrains=[('flat','Flat ground'),('inverse_pyramid_stairs','Stair ascent'),
                  ('pyramid_stairs','Stair descent'),('rough_pyramid_slope','Slope'),
                  ('discrete_obstacles','Obstacles'),('rough','Rough ground')]
        for i,(terrain,label) in enumerate(terrains):
            x=216+(i%3)*504;y=268+(i//3)*335
            self.video(im,self.sim_dir/(self.walk_prefix+terrain+'.mp4'),t+6,(x,y,480,270),i*.12,1.35,.62)
            text(im,label,(x+4,y+284),25,INK,500)
        text(im,'Same walking reference · Depth student',(100,233),22,MUTED)

    def styles(self,im,scene,t):
        self.header(im,scene,t)
        clips=[('walk-up.mp4','Normal walking'),('jog-turn.mp4','Turn-start jog'),
               ('jog-asymmetric.mp4','Injured-torso jog'),('walk-weakened.mp4','Weakened walking')]
        for i,(clip,label) in enumerate(clips):
            x=124+i*424
            self.video(im,clip,t,(x,310,400,400),i*.15)
            text(im,label,(x+4,736),25,INK,500)
        text(im,'Ascending stairs · Depth student',(128,832),24,MUTED)

    def real(self,im,scene,t,vr=False):
        self.header(im,scene,t,size=57)
        clips=[('vr-indoor.mp4','Over the indoor steps.'),('vr-grass.mp4','On the grass.')] if vr else [
              ('planner-stone-up.mp4','Up the stone steps.'),('planner-wood-down.mp4','Down the wooden steps.')]
        midpoint=scene['duration']/2
        index=int(t>=midpoint);local=t-index*midpoint
        image=self.clip(clips[index][0],local,1104,621)
        previous=self.clip(clips[0][0],t,1104,621) if index==1 and local<.6 else None
        if previous is not None:image=Image.blend(previous,image,appear(local,0,.6))
        masked_paste(im,image,(720,320),24,appear(t,.2))
        animated_text(im,'VR teleoperation' if vr else 'SONIC Planner',(96,458),t,.3,43,TEAL)
        paragraph(im,'Depth + proprioception.\nThe same deployed student policy.',(100,550),510,31)
        text(im,clips[index][1],(734,284),25,INK,500)
        text(im,'Real hardware · Original playback speed',(100,797),21,MUTED)

    def results(self,im,scene,t):
        self.header(im,scene,t,size=64)
        cue=self.cues(scene)
        metrics=[('SIMULATION SUCCESS','91.6%','SONIC: 58.1%',TEAL,cue[0]),
                 ('OOD TERRAIN SUCCESS','85.8%','SONIC: 43.2%',TEAL,cue[0]+.4),
                 ('REAL-WORLD SUCCESS','117/120','Completed hardware trials',ORANGE,cue[1])]
        for i,(label,value,note,color,delay) in enumerate(metrics):
            x=96+i*584;alpha=appear(t,delay)
            card=Image.new('RGB',(552,380),'white');d=ImageDraw.Draw(card)
            text(card,label,(32,40),21,MUTED,500)
            text(card,value,(30,112),88 if i<2 else 80,color,600,True)
            text(card,note,(32,250),25,MUTED)
            d.rounded_rectangle((32,320,520,326),3,fill=HAIR)
            d.rounded_rectangle((32,320,32+488*appear(t,delay+.3,1.6),326),3,fill=color)
            masked_paste(im,card,(x,382+18*(1-alpha)),22,alpha)
        text(im,'Episode-weighted simulation success · Hardware completion across Planner and VR references',(102,838),23,MUTED)

    def closing(self,im,scene,t):
        self.video(im,'vr-grass.mp4',t,(850,166,974,548),.25)
        animated_text(im,'Perceptive',(96,238),t,.1,92)
        animated_text(im,'SONIC',(96,346),t,.3,112,TEAL)
        text(im,'Keep the prior.\nLearn the correction.',(100,546),45,INK,500,True)
        text(im,'Zikun Zhuang · Ming Lei · Malin Wang · Jun Wang · Zhiyun Lin',(100,814),24,INK)
        text(im,'OPPO Research Institute · SUSTech · Shandong University',(100,864),23,MUTED)

    def frame(self,scene,t):
        image=Image.new('RGB',(W,H),BG)
        kind=scene['kind']
        if kind=='planner':self.real(image,scene,t)
        elif kind=='teleoperation':self.real(image,scene,t,True)
        else:getattr(self,kind)(image,scene,t)
        # Gentle white dissolves and a quiet global progress line.
        opacity=min(appear(t,0,.4),appear(scene['duration']-t,0,.35))
        if opacity<1:image=Image.blend(Image.new('RGB',(W,H),BG),image,opacity)
        draw=ImageDraw.Draw(image)
        draw.line((96,1058,1824,1058),fill=HAIR,width=3)
        progress=(scene['start']+t)/self.timeline['duration']
        draw.line((96,1058,96+1728*progress,1058),fill=TEAL,width=3)
        return image


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--scene')
    args=parser.parse_args()
    timeline=json.loads((BASE/'timeline.json').read_text())
    for i,scene in enumerate(timeline['scenes'],1):scene['number']=i
    film=Film(timeline);out=BASE/'exports';out.mkdir(exist_ok=True)
    if args.preview:
        sheet=Image.new('RGB',(1440,math.ceil(len(timeline['scenes'])/3)*290),'white')
        for i,scene in enumerate(timeline['scenes']):
            frame=film.frame(scene,scene['duration']*.67)
            frame.save(out/f"preview-{scene['id']}.jpg",quality=90)
            thumb=frame.resize((480,270),Image.Resampling.LANCZOS)
            sheet.paste(thumb,((i%3)*480,(i//3)*290))
            ImageDraw.Draw(sheet).text(((i%3)*480+12,(i//3)*290+272),scene['id'],fill='black')
        sheet.save(out/'storyboard-preview.jpg',quality=92)
        print('Storyboard previews rendered',flush=True);return
    scenes=timeline['scenes']
    if args.scene:scenes=[s for s in scenes if s['id']==args.scene]
    for scene in scenes:
        target=BASE/'cache'/f"scene-{scene['id']}.mp4"
        if target.exists():
            print('Cached:',scene['id'],flush=True);continue
        command=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo',
                 '-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
                 '-an','-c:v','libx264','-preset','fast','-crf','19','-threads','4',
                 '-pix_fmt','yuv420p','-movflags','+faststart',str(target)]
        encoder=subprocess.Popen(command,stdin=subprocess.PIPE)
        started=time.time()
        try:
            for frame in range(round(scene['duration']*FPS)):
                encoder.stdin.write(film.frame(scene,frame/FPS).tobytes())
            encoder.stdin.close()
            if encoder.wait()!=0:raise RuntimeError(f'Encoder failed: {scene["id"]}')
        except BaseException:
            encoder.kill();encoder.wait();target.unlink(missing_ok=True);raise
        print(f"Rendered {scene['id']}: {scene['duration']:.2f}s in {time.time()-started:.1f}s",flush=True)
    if args.scene:return
    listing=BASE/'cache/concat.txt'
    listing.write_text('\n'.join(f"file 'scene-{s['id']}.mp4'" for s in scenes)+'\n')
    clean=out/'perceptive-sonic-clean.mp4'
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0',
                    '-i',str(listing),'-i',str(out/'narration.wav'),'-map','0:v:0','-map','1:a:0',
                    '-c:v','copy','-af','loudnorm=I=-16:TP=-1.5:LRA=9','-c:a','aac','-b:a','192k',
                    '-ar','48000','-movflags','+faststart','-shortest',str(clean)],check=True)
    subtitles=out/'perceptive-sonic.en.ass'
    final=out/'perceptive-sonic-project-film.mp4'
    font_directory=BASE/'cache/fonts'
    font_directory.mkdir(exist_ok=True)
    for source in (SITE/'assets/fonts').glob('*.ttf'):
        shutil.copyfile(source,font_directory/source.name)
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(clean),
                    '-vf',f"ass={subtitles}:fontsdir={font_directory}",'-c:v','libx264',
                    '-preset','fast','-crf','19','-threads','4','-pix_fmt','yuv420p',
                    '-c:a','copy','-movflags','+faststart',str(final)],check=True)
    print('Film complete:',final,flush=True)


if __name__=='__main__':main()
