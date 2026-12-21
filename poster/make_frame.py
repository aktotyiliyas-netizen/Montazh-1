# Убирает «шахматный» фон из JPEG-рамки и сохраняет frame.png с прозрачностью
import sys, numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd
im=np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(int)
mx=im.max(2);mn=im.min(2)
bg=((mx-mn)<14)&(mx<78)
fg=nd.binary_opening(~bg,iterations=1)
lab,n=nd.label(~fg);sizes=nd.sum(np.ones_like(lab),lab,range(1,n+1))
fg|=np.isin(lab,np.where(sizes<150)[0]+1)
fg=nd.binary_closing(fg,iterations=1)
# снимаем тёмную кайму: тёмные малонасыщенные пиксели рядом с фоном
sat=mx-mn
for _ in range(4):
    edge=fg&~nd.binary_erosion(fg)
    fg&=~(edge&(mx<95)&(sat<45))
fg=nd.binary_erosion(fg,iterations=1)
# убираем мелкие оторванные кусочки
lab,n=nd.label(fg);sizes=nd.sum(np.ones_like(lab),lab,range(1,n+1))
fg&=~np.isin(lab,np.where(sizes<60)[0]+1)
a=Image.fromarray((fg*255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.0))
out=Image.fromarray(im.astype('uint8')).convert('RGBA');out.putalpha(a);out.save('frame.png')
