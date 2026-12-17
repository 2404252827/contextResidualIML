from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np, torch, torch.nn as nn
from datasets import build_dataloaders
from models import KmerSegMILModel, load_m6anet_weights
from train_baselines import set_seed, load_config, compute_metrics, choose_threshold

def run_eval(model, loader, device, criterion=None):
    model.eval(); probs=[]; labels=[]; total_loss=0.0; n=0
    with torch.no_grad():
        for batch in loader:
            x=batch['features'].to(device); k=batch['kmer_ids'].to(device); y=batch['label'].to(device); out=model(x,k)
            if criterion is not None: loss=criterion(out['site_logits'],y); total_loss+=float(loss.item())*len(y)
            probs.append(out['site_probs'].detach().cpu().numpy()); labels.append(y.detach().cpu().numpy()); n+=len(y)
    probs=np.concatenate(probs); labels=np.concatenate(labels); threshold=choose_threshold(labels,probs); metrics=compute_metrics(labels,probs,threshold); metrics['loss']=total_loss/max(n,1) if criterion is not None else None; return metrics

def collect_stats(model, loader, device):
    model.eval(); seg_total=None; gate_total=None; count=0
    with torch.no_grad():
        for batch in loader:
            out=model(batch['features'].to(device),batch['kmer_ids'].to(device)); sw=out['segment_weights'].detach().cpu().numpy(); gate=out['gate'].detach().cpu().numpy(); seg_sum=sw.sum(axis=(0,1)); gate_sum=float(gate.sum()); seg_total=seg_sum if seg_total is None else seg_total+seg_sum; gate_total=gate_sum if gate_total is None else gate_total+gate_sum; count+=sw.shape[0]*sw.shape[1]
    return (seg_total/max(count,1)).tolist(), float(gate_total/max(count,1))

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--config',required=True); parser.add_argument('--epochs',type=int,default=None); parser.add_argument('--batch-size',type=int,default=None); parser.add_argument('--num-workers',type=int,default=None); parser.add_argument('--device',default=None); parser.add_argument('--save-dir',default=None); args=parser.parse_args(); cfg=load_config(args.config)
    if args.epochs is not None: cfg['epochs']=args.epochs
    if args.batch_size is not None: cfg['batch_size']=args.batch_size
    if args.num_workers is not None: cfg['num_workers']=args.num_workers
    if args.device is not None: cfg['device']=args.device
    device=torch.device(cfg.get('device','cuda') if torch.cuda.is_available() else 'cpu'); set_seed(cfg['seed']); datasets,loaders=build_dataloaders(data_dir=cfg['data_dir'],batch_size=cfg['batch_size'],num_workers=cfg['num_workers'],max_reads=cfg['max_reads'],min_reads=cfg['min_reads'],sample_mode=cfg['sample_mode'],seed=cfg['seed'],normalize=cfg['normalize'],norm_path=cfg['norm_path']); print({k:len(v) for k,v in datasets.items()})
    model=KmerSegMILModel(input_dim=9,num_positions=3,stats_dim=3,hidden_dim=cfg['hidden_dim'],dropout=cfg['dropout'],use_segmentation=True,gate_init_bias=cfg['gate_init_bias']).to(device)
    if cfg.get('m6anet_checkpoint'): load_m6anet_weights(model,cfg['m6anet_checkpoint'],map_location='cpu'); print('loaded m6Anet fixed branch:',cfg['m6anet_checkpoint'])
    if cfg.get('freeze_fixed',True):
        for name,param in model.named_parameters():
            if name.startswith('kmer_embedding') or name.startswith('fixed_features') or name.startswith('fixed_head'): param.requires_grad=False
        print('fixed branch frozen')
    train_labels=datasets['Train'].meta['modification_status'].astype(float).to_numpy(); n_pos=float(train_labels.sum()); n_neg=float(len(train_labels)-n_pos); weight=None
    if cfg.get('use_pos_weight',False): weight=torch.tensor(n_neg/max(n_pos,1.0),device=device)
    criterion=nn.BCEWithLogitsLoss(pos_weight=weight); optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=cfg['lr'],weight_decay=cfg.get('weight_decay',0.0)); save_dir=Path(args.save_dir) if args.save_dir else Path(__file__).resolve().parent/'experiments'/'kmer_segmentation_mil'; save_dir.mkdir(parents=True,exist_ok=True); best_val=-1.0; best_epoch=0; patience=cfg.get('patience',5); history=[]; aux_weight=float(cfg.get('aux_seg_weight',0.0))
    for epoch in range(1,cfg['epochs']+1):
        model.train(); total_loss=0.0; n=0
        for batch in loaders['Train']:
            x=batch['features'].to(device); k=batch['kmer_ids'].to(device); y=batch['label'].to(device); optimizer.zero_grad(); out=model(x,k); loss=criterion(out['site_logits'],y)
            if aux_weight>0: loss=loss+aux_weight*criterion(out['seg_site_logits'],y)
            loss.backward(); optimizer.step(); total_loss+=float(loss.item())*len(y); n+=len(y)
        val_metrics=run_eval(model,loaders['Val'],device,criterion); rec={'epoch':epoch,'train_loss':total_loss/max(n,1),'val':val_metrics}; history.append(rec); print(f"Epoch {epoch}/{cfg['epochs']} train_loss={rec['train_loss']:.5f} val_pr_auc={val_metrics['pr_auc']:.5f} val_roc_auc={val_metrics['roc_auc']:.5f}")
        if val_metrics['pr_auc'] is not None and val_metrics['pr_auc']>best_val: best_val=val_metrics['pr_auc']; best_epoch=epoch; torch.save({'model_state':model.state_dict(),'config':cfg,'epoch':epoch,'val_metrics':val_metrics},save_dir/'best_model.pt')
        elif epoch-best_epoch>=patience: print('Early stopping'); break
    checkpoint=torch.load(save_dir/'best_model.pt',map_location=device,weights_only=False); model.load_state_dict(checkpoint['model_state']); test_metrics=run_eval(model,loaders['Test'],device,criterion); mean_seg,mean_gate=collect_stats(model,loaders['Test'],device); summary={'best_epoch':int(checkpoint['epoch']),'best_val':checkpoint['val_metrics'],'test':test_metrics,'mean_segment_weights':mean_seg,'mean_gate':mean_gate,'config':cfg}; (save_dir/'metrics.json').write_text(json.dumps(summary,indent=2),encoding='utf-8'); (save_dir/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8'); print('TEST',json.dumps(test_metrics,indent=2)); print('mean_segment_weights',mean_seg,'mean_gate',mean_gate); print('saved',save_dir)

if __name__=='__main__': main()
