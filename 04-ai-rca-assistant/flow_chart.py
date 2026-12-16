import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
BLUE='#2b83c6'; RED='#c0392b'; GREY='#95a5a6'; TEAL='#397F78'
fig,ax=plt.subplots(figsize=(10,4.8)); ax.set_xlim(-2,100); ax.set_ylim(0,48); ax.axis('off')
def box(x,y,w,h,t,c='#eaf2fb',ec=BLUE,bold=False):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.4,rounding_size=1.2',fc=c,ec=ec,lw=1.6))
    ax.text(x+w/2,y+h/2,t,ha='center',va='center',fontsize=9.5,fontweight='bold' if bold else 'normal',color='#172B46')
def arr(x1,y1,x2,y2,lab=None,dx=0.6,dy=0.8):
    ax.annotate('',xy=(x2,y2),xytext=(x1,y1),arrowprops=dict(arrowstyle='->',color='#555',lw=1.3))
    if lab: ax.text((x1+x2)/2+dx,(y1+y2)/2+dy,lab,fontsize=8.5,color='#555')
ax.text(-1,46,'19 nodes: SQL facts in, ranked root causes and actions out, every Monday',fontsize=12.5)
y=28;h=8
box(0,y,13,h,'Every Monday\n08:00')
box(17,y,15,h,'Weekly facts\n(DuckDB SQL)')
box(36,y,17,h,'Find what moved\nand why',c='#fbeaea',ec=RED,bold=True)
box(57,y,14,h,'Moved 25%\nor more?',c='#fdf2e9',ec='#d68910')
box(76,y,19,h,'Gemini writes\nthe note',c='#e8f3f1',ec=TEAL)
for a,b in [(13.4,17),(32.4,36),(53.4,57),(71.4,76)]: arr(a,y+h/2,b,y+h/2)
ax.text(71.6,y+h/2+1.2,'yes',fontsize=8.5,color='#555')
ax.text(37,y-1.2,'11 cause checks: closure, bank holiday,\nreversed order, big order, customer,\nnew buyers, guests, country, mix',fontsize=8.2,color=RED,va='top')
box(76,12,19,8,'Keep AI text, or rule\nsummary if no key',c='#f4f6f7',ec=GREY)
arr(85.5,y-0.4,85.5,20.4)
box(57,1,14,8,'Report (.md)\nand run log',bold=True)
arr(64,y-0.4,64,9.4,'no',dx=0.8,dy=4)
arr(75.6,16,71.4,7)
box(36,1,17,8,'Email report\n(Gmail, off)',c='#f4f6f7',ec=GREY)
arr(56.6,5,53.4,5)
fig.tight_layout(); fig.savefig('rca_flow.png',dpi=160); plt.close()
