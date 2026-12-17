from __future__ import annotations
import argparse, json, random
from pathlib import Path
import numpy as np, torch, torch.nn as nn, yaml
from sklearn.metrics import accuracy_score, average_precision_score, f1_score, matthews_corrcoef, precision_score, recall_score, roc_auc_score
from datasets import build_dataloaders
from models import FixedWindowMILModel

def set_seed(seed):
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    if torch.cuda.is_available(): torch.cuda.manual_seed_all(seed)

def load_config(path):
    with open(path,'r',encoding='utf-8') as f: return yaml.safe_load(f)

def compute_metrics(labels, probs, threshold):
    preds=(probs>=threshold).astype(np.int64)
    return {
        'roc_auc': float(roc_auc_score(labels,probs)) if len(np.unique(labels))>1 else None,
        'pr_auc': float(average_precision_score(labels,probs)) if len(np.unique(labels))>1 else None,
        'accuracy': float(accuracy_score(labels,preds)),
        'precision': float(precision_score(labels,preds,zero_division=0)),
        'recall': float(recall_score(labels,preds,zero_division=0)),
        'f1': float(f1_score(labels,preds,zero_division=0)),
        'mcc': float(matthews_corrcoef(labels,preds)),
        'threshold': float(threshold),
    }

def choose_threshold(labels, probs):
    best_threshold=0.5; best_f1=-1.0
    for threshold in np.linspace(0.05,0.95,91):
        f1=f1_score(labels,(probs>=threshold).astype(np.int64),zero_division=0)
        if f1>best_f1: best_f1=float(f1); best_threshold=float(threshold)
    return best_threshold

def run_eval(model, loader, device, criterion=None):
    model.eval(); probs=[]; labels=[]; total_loss=0.0; n=0
    with torch.no_grad():
        for batch in loader:
            x=batch['features'].to(device); y=batch['label'].to(device)
            out=model(x); logits=out['site_logits']
            if criterion is not None:
                loss=criterion(logits,y); total_loss+=float(loss.item())*len(y)
            probs.append(out['site_probs'].detach().cpu().numpy())
            labels.append(y.detach().cpu().numpy()); n+=len(y)
    probs=np.concatenate(probs); labels=np.concatenate(labels)
    threshold=choose_threshold(labels,probs)
    metrics=compute_metrics(labels,probs,threshold)
    metrics['loss']=total_loss/max(n,1) if criterion is not None else None
    return metrics

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',required=True)
    parser.add_argument('--epochs',type=int,default=None)
    parser.add_argument('--batch-size',type=int,default=None)
    parser.add_argument('--num-workers',type=int,default=None)
    parser.add_argument('--device',default=None)
    parser.add_argument('--save-dir',default=None)
    parser.add_argument('--no-pos-weight',action='store_true')
    args=parser.parse_args()
    cfg=load_config(args.config)
    if args.epochs is not None: cfg['epochs']=args.epochs
    if args.batch_size is not None: cfg['batch_size']=args.batch_size
    if args.num_workers is not None: cfg['num_workers']=args.num_workers
    if args.device is not None: cfg['device']=args.device
    device=torch.device(cfg.get('device','cuda') if torch.cuda.is_available() else 'cpu')
    set_seed(cfg['seed']); encoder_type=cfg['encoder_type']
    datasets,loaders=build_dataloaders(data_dir=cfg['data_dir'],batch_size=cfg['batch_size'],num_workers=cfg['num_workers'],max_reads=cfg['max_reads'],min_reads=cfg['min_reads'],sample_mode=cfg['sample_mode'],seed=cfg['seed'])
    print({k:len(v) for k,v in datasets.items()})
    train_labels=datasets['Train'].meta['modification_status'].astype(float).to_numpy()
    n_pos=float(train_labels.sum()); n_neg=float(len(train_labels)-n_pos); pos_weight=n_neg/max(n_pos,1.0)
    print('train positives',int(n_pos),'negatives',int(n_neg),'pos_weight',pos_weight)
    model=FixedWindowMILModel(encoder_type=encoder_type,input_dim=9,hidden_dim=cfg['hidden_dim'],dropout=cfg['dropout']).to(device)
    optimizer=torch.optim.AdamW(model.parameters(),lr=cfg['lr'],weight_decay=cfg.get('weight_decay',0.0))
    weight=None if args.no_pos_weight or not cfg.get('use_pos_weight',True) else torch.tensor(pos_weight,device=device)
    criterion=nn.BCEWithLogitsLoss(pos_weight=weight)
    save_dir=Path(args.save_dir) if args.save_dir else Path(__file__).resolve().parent/'experiments'/f'baseline_{encoder_type}'
    save_dir.mkdir(parents=True,exist_ok=True)
    best_val=-1.0; best_epoch=0; patience=cfg.get('patience',5); history=[]
    for epoch in range(1,cfg['epochs']+1):
        model.train(); total_loss=0.0; n=0
        for batch in loaders['Train']:
            x=batch['features'].to(device); y=batch['label'].to(device)
            optimizer.zero_grad(); out=model(x); loss=criterion(out['site_logits'],y); loss.backward(); optimizer.step()
            total_loss+=float(loss.item())*len(y); n+=len(y)
        val_metrics=run_eval(model,loaders['Val'],device,criterion)
        rec={'epoch':epoch,'train_loss':total_loss/max(n,1),'val':val_metrics}; history.append(rec)
        print(f"Epoch {epoch}/{cfg['epochs']} train_loss={rec['train_loss']:.5f} val_pr_auc={val_metrics['pr_auc']:.5f} val_roc_auc={val_metrics['roc_auc']:.5f}")
        if val_metrics['pr_auc'] is not None and val_metrics['pr_auc']>best_val:
            best_val=val_metrics['pr_auc']; best_epoch=epoch
            torch.save({'model_state':model.state_dict(),'config':cfg,'epoch':epoch,'val_metrics':val_metrics},save_dir/'best_model.pt')
        elif epoch-best_epoch>=patience:
            print('Early stopping'); break
    checkpoint=torch.load(save_dir/'best_model.pt',map_location=device,weights_only=False)
    model.load_state_dict(checkpoint['model_state'])
    test_metrics=run_eval(model,loaders['Test'],device,criterion)
    summary={'encoder_type':encoder_type,'best_epoch':int(checkpoint['epoch']),'best_val':checkpoint['val_metrics'],'test':test_metrics,'config':cfg}
    (save_dir/'metrics.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    (save_dir/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
    print('TEST',json.dumps(test_metrics,indent=2)); print('saved',save_dir)

if __name__=='__main__': main()
