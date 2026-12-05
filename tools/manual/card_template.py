"""STANDARD hand-made Bus Watch card layout (set 5 Dec 2026). Copy this file, change the title/sub/rows/REF and run.
Layout: everything inside the ticket card - blue NORTHERN BEACHES BUSES bar, title + subtitle, DAY & TIME, PERIOD,
stat rows, REF as grey last row. Only the source footer + site link sit below the card. 1080x1350.
Example = Allambie Heights group card BW-051226-1106-H."""
import sys;sys.path.insert(0,'tools')
from card_styles import *
from PIL import Image, ImageDraw
REF="BW-051226-1106-H"
t=TICKET[0];W,H=1080,1350
im=Image.new("RGBA",(W,H),t["bg"]);dr=ImageDraw.Draw(im)
for y in range(0,W+H,60): dr.line((0,y,y,0),fill=mix(t["bg"],"#ffffff",.35),width=14)
x0,y0,x1,y1=60,50,1020,1205
card(im,(x0,y0,x1,y1),36,t["paper"],22,10,60);dr=ImageDraw.Draw(im)
dr.rounded_rectangle((x0,y0,x1,y0+110),36,fill=t["acc"]);dr.rectangle((x0,y0+60,x1,y0+110),fill=t["acc"])
bus(dr,x0+45,y0+33,30,"white",t["acc"],"white",None)
dr.text((x0+130,y0+55),"NORTHERN BEACHES BUSES",font=F(38,"Black"),fill="white",anchor="lm")
dr.text((540,y0+185),"Allambie Heights buses",font=F(60,"Black"),fill=NAVY,anchor="mm")
dr.text((540,y0+250),"Routes 280, 166 & 174X since tracking began",font=F(32,"SemiBold"),fill=GREY,anchor="mm")
dr.line((x0+50,y0+295,x1-50,y0+295),fill=mix(t["paper"],NAVY,.15),width=3)
y=y0+345
def row(l,v,c=NAVY,s=44):
    global y
    dr.text((x0+50,y),l,font=F(30,"Bold"),fill=t["muted"],anchor="lm")
    dr.text((x1-50,y),v,font=fit(dr,v,"Black",s,560),fill=c,anchor="rm");y+=76
row("DAY & TIME","Sat 5 Dec 2026 · 11:06am",NAVY,40)
row("PERIOD","27 Nov – 5 Dec 2026",NAVY,40)
dr.line((x0+50,y-25,x1-50,y-25),fill=mix(t["paper"],NAVY,.15),width=3);y+=10
row("ROUTE 280","30 of 714 cancelled")
dr.text((x1-50,y-40),"about 1 in 24 trips",font=F(28,"SemiBold"),fill=GREY,anchor="rm");y+=14
row("ROUTE 166","48 of 1,089 cancelled")
dr.text((x1-50,y-40),"about 1 in 23 trips",font=F(28,"SemiBold"),fill=GREY,anchor="rm");y+=14
row("ROUTE 174X","10 of 124 cancelled","#d62d20")
dr.text((x1-50,y-40),"about 1 in 12 trips · 7 were AM to city",font=F(28,"SemiBold"),fill=GREY,anchor="rm");y+=14
dr.line((x0+50,y-25,x1-50,y-25),fill=mix(t["paper"],NAVY,.15),width=3);y+=10
row("ALL 3 ROUTES","88 of 1,927 · 1 in 22")
row("WHOLE NETWORK","1 in 27",GREY)
row("WORST DAY","Wed 2 Dec · 21")
row("TODAY SO FAR","0 of 51 cancelled","#1e8e3e")
row("REF",REF,t["muted"],34)
foot="Northern Beaches bus network (Keolis Region 8) · School & charter excluded · Data: TfNSW"
dr.text((540,1245),foot,font=fit(dr,foot,"SemiBold",26,980),fill=t["foot"],anchor="mm")
dr.text((540,1295),"nbbuswatch.github.io",font=F(34,"Black"),fill=NAVY,anchor="mm")
im.convert("RGB").save(f"data/social/copies/{REF}.png")
