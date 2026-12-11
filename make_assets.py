"""Generate logo, screenshots, slides from real demo output. PIL only."""
import os, textwrap
from PIL import Image, ImageDraw, ImageFont
from gauntlet import compare_mechanisms
from app import table
B=os.path.dirname(os.path.abspath(__file__)); A=os.path.join(B,"assets"); S=os.path.join(A,"slides")
os.makedirs(S,exist_ok=True)
BG=(8,17,32); PANEL=(15,30,52); TEAL=(45,212,191); AMB=(251,191,36); RED=(248,113,113); W=(240,248,255); M=(148,179,204)
def F(n,bold=True,mono=False):
 p="/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if mono and bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf" if mono else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
 return ImageFont.truetype(p,n)
def wrap(d,t,x,y,font,fill=W,width=42,leading=1.25):
 for p in t.split("\n"):
  for l in textwrap.wrap(p,width=width) or [""]:
   d.text((x,y),l,font=font,fill=fill); y+=int(font.size*leading)
 return y
def logo():
 im=Image.new("RGB",(1024,1024),BG); d=ImageDraw.Draw(im)
 d.rounded_rectangle([48,48,976,976],radius=150,outline=TEAL,width=10)
 # shield / gauntlet
 d.polygon([(512,130),(760,230),(760,520),(512,760),(264,520),(264,230)],fill=PANEL,outline=TEAL,width=12)
 # network nodes
 nodes=[(512,300),(390,420),(634,420),(450,570),(580,570),(512,470)]
 for a,b in [(0,1),(0,2),(1,3),(2,4),(3,5),(4,5),(1,5),(2,5)]:
  d.line([nodes[a],nodes[b]],fill=(70,140,160),width=8)
 for i,(x,y) in enumerate(nodes):
  c=AMB if i==5 else TEAL; d.ellipse([x-34,y-34,x+34,y+34],fill=c,outline=W,width=5)
 d.text((512,815),"SUBNET",font=F(74),fill=W,anchor="ma")
 d.text((512,890),"GAUNTLET",font=F(54),fill=TEAL,anchor="ma")
 im.save(os.path.join(B,"logo.png"),optimize=True)
def base(title,sub="Synthetic seeded demo — no chain data"):
 im=Image.new("RGB",(1600,900),BG); d=ImageDraw.Draw(im)
 d.rectangle([0,0,1600,12],fill=TEAL); d.text((70,48),title,font=F(52),fill=W)
 d.text((72,118),sub,font=F(25,False),fill=AMB); return im,d
def screenshots():
 data=compare_mechanisms()
 im,d=base("Real demo output: python3 app.py")
 d.rounded_rectangle([60,170,1540,845],radius=24,fill=(4,10,20),outline=(40,80,105),width=3)
 y=188
 for l in table().splitlines():
  d.text((90,y),l,font=F(19,False,True),fill=TEAL if l.startswith(("SUBNET","Mechanism")) else W); y+=21
 im.save(f"{A}/screenshot-1-cli-output.png",optimize=True)
 # chart sybil
 im,d=base("Sybil copies: who gets the emission?")
 vals=[]
 for m in ("naive","dedup","first_seen"):
  r=[x for x in data[m] if x['scenario']=='sybil_copies'][0]; vals.append((m,r['attacker_share'],r['honest_top_share']))
 y=260
 for m,a,t in vals:
  d.text((80,y),m,font=F(36),fill=W)
  for j,(v,c,lab) in enumerate([(a,RED,"copies"),(t,TEAL,"original top miner")]):
   yy=y+55+j*58; d.text((80,yy),lab,font=F(23,False),fill=M)
   d.rounded_rectangle([360,yy,360+max(8,int(v*1800)),yy+38],radius=10,fill=c)
   d.text((380+int(v*1800),yy),f"{v:.1%}",font=F(30),fill=W)
  y+=205
 im.save(f"{A}/screenshot-2-sybil-chart.png",optimize=True)
 # attacks
 im,d=base("Attack scenarios under naive scoring")
 y=230
 for r in data['naive']:
  d.rounded_rectangle([70,y,1530,y+92],radius=18,fill=PANEL)
  d.text((100,y+24),r['scenario'].replace('_',' '),font=F(34),fill=W)
  d.text((760,y+24),f"attacker {r['attacker_share']:.1%}",font=F(32),fill=RED if r['attacker_share']>.1 else AMB)
  d.text((1120,y+24),f"top miner {r['honest_top_share']:.1%}",font=F(30,False),fill=TEAL); y+=115
 d.text((70,825),"Yuma clipping blunts collusion. The subnet scoring rule must catch copies.",font=F(27),fill=W)
 im.save(f"{A}/screenshot-3-attacks.png",optimize=True)
SLIDES=[
("Subnet Gauntlet","Stress-test a Bittensor subnet's incentive mechanism against attackers — before mainnet does it for you.\n\nTrack 2: Developer Tools & Infrastructure\nSynthetic seeded demo. No live chain results claimed."),
("The problem","A subnet mechanism can look correct for honest miners and still pay attackers.\n\nColluding validators, sybil copies, weight copiers and lazy validators need to be measured, not guessed at."),
("What we built","A standard-library Python simulator of the core Yuma Consensus epoch:\n\n- stake-weighted kappa-majority clipping\n- ranks and trust\n- EMA bonds and dividends\n- pluggable subnet scoring rules"),
("Run the gauntlet","One command runs baseline plus four named attacks across three mechanisms: naive, dedup and first-seen.\n\npython3 app.py\n\nNo wallet, chain, keys or paid APIs."),
("Finding 1: collusion","A cabal with 30% of stake puts everything on the worst miner.\n\nYuma clipping holds that miner to 3.2% of emission.\n\nConsensus helps — within its limits."),
("Finding 2: sybil copies","Five copies submit the best miner's output and do no new work.\n\nUnder naive scoring, copies take 42.0% of emission.\n\nYuma cannot see that the outputs are identical."),
("A fix can hurt the victim","Naive dedup cuts copies to 8.8% — but also drops the original miner from 14.1% to 1.7%.\n\nThat is exactly the trade-off a subnet team needs to catch in testing."),
("First-seen credit","Earliest submitter keeps credit; later copies get zero.\n\nOriginal: 13.9%\nCopies: 0.0%\n\nProduction caveat: this needs trustworthy timestamps."),
("Why it matters","Subnet teams can turn incentive robustness into a repeatable test — and eventually a CI gate:\n\nFail the build if sybil share exceeds a chosen threshold."),
("Roadmap & disclosure","Next: replay exported weight matrices, adaptive cabals, timing games and richer reports.\n\nSimplified epoch; synthetic data; built with an AI coding agent under the entrant's direction.\n\nSubnet Gauntlet: test the incentive before attackers do.")]
def slides():
 imgs=[]
 for i,(t,body) in enumerate(SLIDES,1):
  im,d=base(t)
  if i==4:
   src=Image.open(f"{A}/screenshot-1-cli-output.png"); src.thumbnail((1050,590)); im.paste(src,(480,210))
   wrap(d,body,70,220,F(30,False),W,24)
  elif i in (6,7,8):
   src=Image.open(f"{A}/screenshot-2-sybil-chart.png"); src.thumbnail((900,506)); im.paste(src,(640,250))
   wrap(d,body,70,220,F(32,False),W,30)
  elif i==1:
   src=Image.open(os.path.join(B,"logo.png")); src.thumbnail((520,520)); im.paste(src,(1000,230))
   wrap(d,body,70,240,F(36,False),W,38)
  else: wrap(d,body,90,240,F(40,False),W,58,1.3)
  d.text((1500,830),f"{i}/{len(SLIDES)}",font=F(24,False),fill=M,anchor="ma")
  p=f"{S}/slide-{i:02d}.png"; im.save(p,optimize=True); imgs.append(im)
 imgs[0].save(f"{A}/pitch-deck.pdf",save_all=True,append_images=imgs[1:],resolution=150)
if __name__=="__main__": logo(); screenshots(); slides(); print("assets done")
