# Растягивает рамку frame.png под 1080x1920 без искажений: верх и низ как есть, середина боков дорисовывается
import numpy as np
from PIL import Image
f=Image.open('frame.png'); W=1080; s=W/f.width
def part(y0,y1,h=None):
    p=f.crop((0,y0,f.width,y1)); return p.resize((W,h or round((y1-y0)*s)),Image.LANCZOS)
top=part(0,560); bot=part(440,1000); mid=part(330,670,560)
H=1920; canvas=Image.new('RGBA',(W,H),(0,0,0,0))
def feather(im,fade_top,fade_bot):
    a=np.asarray(im).copy().astype(float); h=a.shape[0]; m=np.ones(h)
    if fade_top: m[:fade_top]=np.linspace(0,1,fade_top)
    if fade_bot: m[h-fade_bot:]=np.linspace(1,0,fade_bot)
    a[...,3]*=m[:,None]; return Image.fromarray(a.astype('uint8'))
mid_y=(H-mid.height)//2
canvas.alpha_composite(feather(mid,30,30),(0,mid_y))
canvas.alpha_composite(feather(top,0,50),(0,0))
canvas.alpha_composite(feather(bot,50,0),(0,H-bot.height))
canvas.save('frame_1080x1920.png')
