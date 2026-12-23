"""Estimate Egyptian digit and letter counts without inferring missing glyphs."""
from train_regional import *
torch.manual_seed(295)
x,y=data('eg','train')
vx,vy=data('eg','validation')
def sizes(split):
    return torch.tensor([[sum(c.isdigit() for c in t),sum(c.isalpha() for c in t)] for _,t,_ in samples('eg',split)],device=device)
y=sizes('train');vy=sizes('validation')
base=model('eg')
base.load_state_dict(torch.load(ROOT/'eg-difficult.pt',weights_only=True,map_location='cpu'))
net=nn.Sequential(*list(base.children())[:-2],nn.Conv1d(128,32,3,padding=1),nn.ReLU(),nn.Flatten(),nn.Dropout(.3),nn.Linear(1024,10),nn.Unflatten(1,(2,5))).to(device)
opt=torch.optim.AdamW(net.parameters(),lr=.001)
schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,38,eta_min=.0001)
grid=torch.arange(128,device=device).reshape(1,1,1,128)
for epoch in range(38):
    net.train()
    for idx in torch.randperm(len(x),device=device).split(96):
        batch=x[idx]
        rand=lambda:torch.rand(len(idx),1,1,1,device=device)
        glare=(1.6+rand()*3.6)*torch.exp(-((grid-7-rand()*114)/(7+rand()*14))**2)
        batch=torch.minimum(batch+glare,rand()*1.3+.8)
        batch=batch+torch.randn_like(batch)*.08
        batch=(batch-batch.mean((2,3),keepdim=True))/batch.std((2,3),keepdim=True).clamp(min=.18)
        loss=nn.functional.cross_entropy(net(batch).flatten(0,1),y[idx].flatten())
        opt.zero_grad();loss.backward();opt.step()
    schedule.step()
    net.eval()
    with torch.no_grad():
        print(epoch,float((net(vx).argmax(-1)==vy).all(1).float().mean()),flush=True)
torch.onnx.export(net.cpu().eval(),torch.zeros(1,1,32,128),str(ROOT/'eg-layout.onnx'),input_names=['image'],opset_version=17,dynamo=False)
