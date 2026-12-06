"""Write an 18 s, 15-construction offline engine example (no narration claim)."""
import json, math
from pathlib import Path
INK='#192c35'; PAPER='#ece2d0'; GOLD='#d6a15f'; MUTED='#78969c'
FONT='assets/DejaVuSans.ttf'; DISPLAY='assets/DejaVuSerif-Bold.ttf'
HEADS=['Hidden delay','Seven desks','Crossed paths','Missing note','Work stopped','Look closer','Shared record','One source','Clear ownership','Direct route','Fewer steps','Better handoffs','Moving again','Lasting value','Connected work']
def rect(box,color=PAPER):return {'shape':'rounded_rectangle','box':box,'fill':color,'radius':6}
def line(points,color=GOLD,width=9):return {'shape':'line','points':points,'fill':color,'stroke_width':width}
def circle(x,y,r,color=GOLD):return {'shape':'ellipse','box':[x-r,y-r,x+r,y+r],'fill':color}
def ring(x,y,r,color=GOLD,width=16):return {**circle(x,y,r,'#00000000'),'stroke':color,'stroke_width':width}
def poly(points,color=GOLD):return {'shape':'polygon','points':points,'fill':color}
def gear(x,y,r,n):
    return [poly([[x+math.cos(j*math.pi/2/n)*r*(1 if j%4<2 else .8),y+math.sin(j*math.pi/2/n)*r*(1 if j%4<2 else .8)] for j in range(n*4)]),circle(x,y,r*.5,INK),ring(x,y,r*.2,PAPER,7)]
def motifs(i):
    if i==0:return [line([50,400,830,400],MUTED,3)],[ring(440,270,205),line([440,270,440,105],PAPER,15),line([440,270,575,305],GOLD,20),circle(440,270,17,PAPER)]
    if i==1:return [rect([70+j*105,330-j%2*100,145+j*105,400-j%2*100],MUTED) for j in range(7)],[poly([[300,65],[560,65],[610,115],[610,335],[300,335]],PAPER),poly([[560,65],[560,115],[610,115]]),line([340,160,555,160],INK),line([340,210,535,210],INK),line([340,260,495,260],INK)]
    if i==2:return [line([30,100,250,100,620,440,850,440],MUTED,18),line([30,440,250,440,620,100,850,100],MUTED,18)],[ring(440,270,125,GOLD,42),line([280,270,600,270],PAPER,17),line([440,110,440,430],PAPER,17),circle(440,270,30)]
    if i==3:return [rect([150,90,680,470],MUTED),rect([180,60,710,440],PAPER)],[rect([245,40,650,460],GOLD),rect([280,80,615,425],INK),line([315,140,570,140],PAPER),line([315,200,530,200],PAPER),poly([[515,40],[650,40],[650,175]],INK)]
    if i==4:return [rect([50,350,830,410],MUTED),*[ring(x,380,16,INK,6) for x in range(85,820,65)]],[poly([[220,160],[380,100],[525,160],[365,220]],PAPER),poly([[220,160],[365,220],[365,370],[220,310]]),poly([[365,220],[525,160],[525,310],[365,370]],MUTED),rect([640,80,675,425],GOLD),line([610,125,705,220],PAPER,15),line([610,220,705,125],PAPER,15)]
    if i==5:return [line([95,y,680,y],MUTED,7) for y in (120,205,290,375)],[ring(385,225,145,PAPER,30),line([490,335,680,490],GOLD,65),circle(385,225,28)]
    if i==6:return [rect([125,100,755,450],MUTED)],[poly([[140,60],[420,110],[420,450],[140,400]],PAPER),poly([[460,110],[740,60],[740,400],[460,450]]),line([440,105,440,450],PAPER,12),line([200,180,360,205],INK),line([200,240,360,265],INK),line([520,205,680,180],INK),line([520,265,680,240],INK)]
    if i==7:
        pts=[(440,60),(730,230),(610,450),(270,450),(150,230)]
        return [line([440,270,x,y],MUTED,12) for x,y in pts],[*[circle(x,y,43,PAPER) for x,y in pts],circle(440,270,110),ring(440,270,70,INK,8)]
    if i==8:return [rect([160,375,720,440],PAPER)],[rect([265,290,625,365],GOLD),poly([[320,290],[370,180],[525,180],[575,290]],PAPER),rect([380,100,515,190],GOLD),circle(448,100,68),line([310,405,590,405],GOLD,14)]
    if i==9:return [line([85,385,250,90,420,410,600,100,800,385],MUTED,9)],[line([90,385,795,385],GOLD,23),poly([[750,340],[820,385],[750,430]]),circle(90,385,35,PAPER),ring(790,385,41,PAPER,8)]
    if i==10:return [rect([130+j*95,400-j*40,205+j*95,480],MUTED) for j in range(6)],[poly([[210,390],[210,280],[410,280],[410,150],[610,150],[610,70],[700,70],[700,390]]),line([250,235,350,235,350,100,580,100],PAPER,12)]
    if i==11:return [poly([[0,430],[290,430],[250,530],[0,530]],MUTED),poly([[590,430],[880,430],[880,530],[630,530]],MUTED)],[line([180,350,700,350],GOLD,35),line([230,350,230,170,440,310,650,170,650,350],PAPER,12),line([230,170,440,65,650,170],GOLD,18),rect([380,275,500,335],PAPER)]
    if i==12:return [ring(440,270,220,MUTED,3)],gear(330,290,170,12)+gear(600,225,105,10)
    if i==13:return [line([100,460,780,460],MUTED,4)],[poly([[365,450],[440,290],[515,450]]),line([440,300,440,95],PAPER,12),line([160,200,720,145],GOLD,18),line([215,195,160,340,270,340,215,195],PAPER),line([665,150,610,295,720,295,665,150],PAPER),circle(440,95,30)]
    pts=[(440+math.cos(j*math.pi/3)*295,270+math.sin(j*math.pi/3)*215) for j in range(6)]
    return [line([440,270,x,y],MUTED,10) for x,y in pts],[*[rect([x-38,y-38,x+38,y+38],PAPER) for x,y in pts],ring(440,270,125,GOLD,30),line([370,270,420,320,515,215],PAPER,18)]
def at_screen(layer,x,y,z=0,scale=1):
    p=1200/(1200+z)
    return {**layer,'x':960+(x-960)/p,'y':540+(y-540)/p,'z':z,'scale':scale/p}
def make_scene():
    shots=[]
    for i,head in enumerate(HEADS):
        start,end=i*36,(i+1)*36;mid,hero=motifs(i)
        layers=[at_screen({'id':'world','role':'background','kind':'texture','texture':'paper','size':[2050,1200],'seed':100+i,'options':{'color':INK,'strength':.035}},960,540,1800),
                at_screen({'id':'mechanism','role':'midground','kind':'shape','size':[880,560],'primitives':mid,'surface_texture':{'kind':'card','seed':200+i},'keyframes':[{'frame':start,'rotation':-1},{'frame':end-1,'rotation':1}]},960,655,0,1.3),
                at_screen({'id':'hero','role':'foreground','kind':'shape','size':[880,560],'primitives':hero,'surface_texture':{'kind':'paper','seed':300+i},'shadow':{'offset':[8,13],'radius':10,'opacity':.45},'keyframes':[{'frame':start,'rotation':1},{'frame':end-1,'rotation':-1}]},960,625,-600,1.13),
                at_screen({'id':'headline','role':'foreground','kind':'text','size':[1480,170],'font':DISPLAY,'font_size':92,'text':head,'color':PAPER,'align':'center','vertical_align':'middle','padding':12,'words':[{'text':w,'start_frame':start+3+j*8,'end_frame':start+11+j*8} for j,w in enumerate(head.split())],'highlight':{'style':'underline','color':GOLD,'width':5}},960,200,-600),
                at_screen({'id':'dust','role':'atmosphere','kind':'texture','texture':'dust','size':[1000,600],'seed':400+i,'animated':True,'options':{'color':PAPER,'opacity':.16,'count':30},'blend_mode':'screen'},960,540,-700,2.1)]
        shots.append({'id':f'S{i+1:02}','start_frame':start,'end_frame':end,'hero_layer':'hero','meaning':{'background':'Workshop materials represent organizational systems.','midground':f'The mechanism of {head.lower()}.','foreground':head,'atmosphere':'Drifting print dust joins the material world.'},'parallax_ratios':{'background':.4,'midground':1,'foreground':2},'camera':{'focal_length':1200,'keyframes':[{'frame':start-4,'x':-15 if i%2==0 else 15,'y':-5,'zoom':1},{'frame':end+4,'x':15 if i%2==0 else -15,'y':5,'zoom':1.025}]},'layers':layers})
    transitions=[];kinds=['dissolve','wipe','iris','fade','foreground_match_cut','passing']
    for i in range(14):
        cut=(i+1)*36;kind=kinds[i%6];t={'from':shots[i]['id'],'to':shots[i+1]['id'],'type':kind,'start_frame':cut-4,'cut_frame':cut,'end_frame':cut+4,'direction':'right','field':INK,'anchor':[.5,.58]}
        if kind=='passing':
            t['passing_layer']='incoming_rule';shots[i+1]['layers'].append(at_screen({'id':'incoming_rule','role':'midground','kind':'shape','size':[100,1200],'primitives':[rect([0,0,100,1200],GOLD)],'surface_texture':{'kind':'paper','seed':900+i},'keyframes':[{'frame':cut-4,'x':-100},{'frame':cut+3,'x':1950},{'frame':cut+12,'x':1830}]},-100,540))
        transitions.append(t)
    return {'schema':'mental-world-compositor/1','width':1920,'height':1080,'fps':30,'total_frames':540,'seed':8123,'background':INK,'brand_colors':[INK,GOLD,PAPER],'purpose':'Silent offline engine example. Word highlights are authored demonstrations, not narration alignment.','timing':{'seconds':18,'bpm':140,'shot_count':15},'motion_blur':{'subframes':3,'shutter':.5},'finishing':{'grade':{'saturation':1},'bloom':{'threshold':.84,'radius':8,'strength':.08},'halation':{'radius':10,'strength':.035,'color':'#e6a16a'},'vignette':{'strength':.14,'roundness':1},'grain':{'strength':.009,'size':1,'luminance_weight':.65}},'shots':shots,'transitions':transitions}
if __name__=='__main__':
    p=Path(__file__).with_name('scene.json');p.write_text(json.dumps(make_scene(),indent=2)+'\n');print(p)
