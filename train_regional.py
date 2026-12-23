"""Train a compact spatial plate reader. Torch is only required offline."""
import sys, torch, cv2, numpy as np
from torch import nn
from regional_data import FA,EG,samples,ROOT
AUG='--difficult' in sys.argv
torch.manual_seed(161 if AUG else 77)
torch.set_num_threads(4)
cv2.setNumThreads(1)
device='mps' if torch.backends.mps.is_available() else 'cpu'

def data(region,split):
    inputs=[];targets=[]
    for im,text,boxes in samples(region,split):
        gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
        if region=='eg':
            gray=gray[int(len(gray)*.31):]
            y=[len(EG)]*32
            for x,k in boxes:
                for i in range(32):
                    if abs(i+.5-x*32)<1.1:y[i]=k
        else:
            if len(text)!=8 or set(text)-set(FA):continue
            y=[FA.index(c) for c in text]
        inputs.append(cv2.resize(gray,(128,32),interpolation=cv2.INTER_AREA))
        targets.append(y)
    x=torch.tensor(np.array(inputs),dtype=torch.float32)[:,None]
    return ((x-x.mean((2,3),keepdim=True))/x.std((2,3),keepdim=True).clamp(min=12)).to(device),torch.tensor(targets).to(device)

def model(region):
    layers=[]
    channels=1
    for i,n in enumerate([24,32,48,64,96]):
        layers.extend([nn.Conv2d(channels,n,3,padding=1,bias=False),nn.BatchNorm2d(n),nn.ReLU()])
        if i<4:layers.append(nn.MaxPool2d((2,2 if i<2 else 1)))
        channels=n
    layers.extend([nn.Flatten(1,2),nn.Conv1d(192,128,3,padding=1),nn.BatchNorm1d(128),nn.ReLU(),nn.Dropout(.15)])
    if region=='eg':layers.append(nn.Conv1d(128,len(EG)+1,1))
    else:
        layers.extend([nn.Conv1d(128,128,7,stride=4,padding=3),nn.BatchNorm1d(128),nn.ReLU(),nn.Dropout(.15),nn.Conv1d(128,len(FA),1)])
    return nn.Sequential(*layers)

def train(region,epochs):
    name=region+('-difficult' if AUG else '')
    x,y=data(region,'train');vx,vy=data(region,'validation')
    net=model(region).to(device)
    print(device,region,x.shape,vx.shape,flush=True)
    opt=torch.optim.AdamW(net.parameters(),lr=.003)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,epochs,eta_min=.0002)
    for epoch in range(epochs):
        net.train()
        for idx in torch.randperm(len(x),device=device).split(128):
            batch=x[idx]
            if epoch<epochs-3:
                if AUG:
                    # Mix clean images with directional blur, soft focus and uneven illumination.
                    kind=int(torch.randint(0,7,()))
                    if kind in (0,1,2):
                        kernel=[(1,5),(3,3),(3,1)][kind]
                        batch=nn.functional.avg_pool2d(batch,kernel,1,tuple(k//2 for k in kernel))
                    if kind in (3,4):
                        shade=nn.functional.interpolate(torch.randn(len(batch),1,2,4,device=device),size=(32,128),mode='bilinear')
                        batch=(batch+.45*shade).clamp(-2.0,1.7)
                    batch=batch+torch.randn_like(batch)*(.14 if kind!=5 else .3)
                else:batch=batch+torch.randn_like(batch)*.085
                batch=batch.roll(int(torch.randint(-1,2,())),dims=2)
                if region=='eg':
                    shift=int(torch.randint(-1,2,()))
                    batch=batch.roll(shift*4,dims=3)
                    target=y[idx].roll(shift,dims=1)
                else:
                    batch=batch.roll(int(torch.randint(-2,3,())),dims=3)
                    target=y[idx]
            else:target=y[idx]
            loss=nn.functional.cross_entropy(net(batch),target)
            opt.zero_grad();loss.backward();opt.step()
        schedule.step()
        net.eval()
        with torch.no_grad():
            acc=torch.cat([net(a).argmax(1) for a in vx.split(128)])==vy
            print(epoch,round(float(acc.float().mean()),4),int(acc.all(1).sum()),flush=True)
            if epoch%5==4 or epoch==epochs-1:torch.save(net.state_dict(),ROOT/(name+'.pt'))
    net=net.cpu().eval()
    torch.onnx.export(net,torch.zeros(1,1,32,128),str(ROOT/(name+'.onnx')),input_names=['image'],opset_version=17,dynamo=False)
if __name__=='__main__':train(sys.argv[1],int(sys.argv[2]))
