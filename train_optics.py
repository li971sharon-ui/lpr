"""Offline augmentation for optical defects. Never reads test images."""
import torch
from torch import nn
from train_regional import data,device,model,ROOT
import sys

def train(region,epochs):
    torch.manual_seed(889)
    x,y=data(region,'train')
    vx,vy=data(region,'validation')
    net=model(region)
    net.load_state_dict(torch.load(ROOT/(region+'-difficult.pt'),weights_only=True,map_location='cpu'))
    net.to(device)
    opt=torch.optim.AdamW(net.parameters(),lr=.00085)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,epochs,eta_min=.00008)
    grid=torch.arange(128,device=device).reshape(1,1,1,128)
    for epoch in range(epochs):
        net.train()
        for idx in torch.randperm(len(x),device=device).split(96):
            batch=x[idx]
            kind=int(torch.randint(0,10,()))
            k=int(torch.randint(3,8,()))
            if kind<3:
                batch=nn.functional.avg_pool2d(batch,(1,k),1,(0,k//2))[:,:,:,:128]
            elif kind<5:
                sign=1 if kind==3 else -1
                batch=sum(batch.roll((sign*round(t*.64),t),dims=(2,3)) for t in range(-k//2+1,k//2+1))/k
            if kind in (5,6,7,8):
                rand=lambda:torch.rand(len(idx),1,1,1,device=device)
                glare=(1.4+rand()*3.4)*torch.exp(-((grid-10-rand()*108)/(6+rand()*16))**2)
                batch=torch.minimum(batch+glare,rand()*1.2+.75)
            batch=batch.roll(int(torch.randint(-2,3,())),dims=2)
            if region=='ir':batch=batch.roll(int(torch.randint(-3,4,())),dims=3)
            batch=batch+torch.randn_like(batch)*.075
            batch=(batch-batch.mean((2,3),keepdim=True))/batch.std((2,3),keepdim=True).clamp(min=.18)
            loss=nn.functional.cross_entropy(net(batch),y[idx])
            opt.zero_grad();loss.backward();opt.step()
        schedule.step()
        net.eval()
        with torch.no_grad():
            acc=torch.cat([net(a).argmax(1) for a in vx.split(128)])==vy
            print(region,epoch,round(float(acc.float().mean()),4),int(acc.all(1).sum()),flush=True)
    torch.onnx.export(net.cpu().eval(),torch.zeros(1,1,32,128),str(ROOT/(region+'-optics.onnx')),input_names=['image'],opset_version=17,dynamo=False)
if __name__=='__main__':train(sys.argv[1],int(sys.argv[2]))
