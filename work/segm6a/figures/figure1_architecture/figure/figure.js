// Hero: none, block diagram of the model architecture.
export const figure = { width: 180, height: 116, name: 'figure1_architecture' };

export default function draw(F, L) {
  const C = L.STYLE.color;
  L.STYLE.text.label = 7;
  L.STYLE.text.small = 6;
  const R = F.root;

  const input = L.box(R, 8, 119, 72, 50, 'Site bag\n20 reads × 9 features', {
    fill: '#F3F3F3', stroke: C.mid, r: 4, F, name: 'input',
  });
  const base = L.box(R, 96, 28, 102, 48, 'm6Anet-compatible\nread branch (MLP)', {
    fill: '#FDF0EC', stroke: '#E64B35', r: 4, F, name: 'base',
  });
  const seg = L.box(R, 96, 120, 102, 48, 'Motif + 3-position\nsoft segmentation', {
    fill: '#EAF7F2', stroke: '#00A087', r: 4, F, name: 'seg',
  });
  const contrast = L.box(R, 96, 212, 102, 56, '', {
    fill: '#F4F0FA', stroke: '#7B5EA7', r: 4, F, name: 'contrast',
  });
  L.text(R, 147, 231, 'Position contrast (9)', {
    size: 7, anchor: 'middle', valign: 'middle', color: '#4B3475',
  });
  L.text(R, 147, 249, 'center−left · center−right · left−right', {
    size: 6.0, anchor: 'middle', valign: 'middle', color: '#4B3475', role: 'annotation',
  });
  const transformer = L.box(R, 220, 116, 92, 56, 'Read-context\nTransformer', {
    fill: '#EAF2FA', stroke: '#3C5488', r: 4, F, name: 'transformer',
  });
  const attention = L.box(R, 330, 28, 108, 48, 'Attention pooling +\nmulti-statistic summary', {
    fill: '#EAF2FA', stroke: '#3C5488', r: 4, F, name: 'attention',
  });
  const residual = L.box(R, 330, 116, 108, 56, 'Residual calibration MLP\nΔ = f(site features)', {
    fill: '#EAF2FA', stroke: '#3C5488', r: 4, F, name: 'residual',
  });
  const output = L.box(R, 454, 119, 48, 50, 'Site\nprobability\nσ(base + Δ)', {
    fill: '#EAF2FA', stroke: '#3C5488', r: 4, F, name: 'output', size: 6.6,
  });

  // input -> three feature branches
  L.arrow(R, [80, 144], seg.ports.left, { width: 0.7 });
  L.arrow(R, [80, 132], base.ports.left, { via: [[88, 132], [88, 52]], width: 0.7, radius: 3 });
  L.arrow(R, [80, 156], contrast.ports.left, { via: [[88, 156], [88, 240]], width: 0.7, radius: 3 });

  // feature branches -> Transformer tokens
  L.arrow(R, base.ports.right, [220, 132], { via: [[204, 52], [204, 132]], width: 0.7, radius: 3 });
  L.arrow(R, seg.ports.right, [220, 144], { width: 0.7 });
  L.arrow(R, contrast.ports.right, [220, 156], { via: [[212, 240], [212, 156]], width: 0.7, radius: 3 });

  // Transformer -> attention pooling and residual calibration
  L.arrow(R, [312, 132], attention.ports.left, { via: [[322, 132], [322, 52]], width: 0.7, radius: 3 });
  L.arrow(R, [312, 144], residual.ports.left, { width: 0.7 });
  L.arrow(R, attention.ports.bottom, residual.ports.top, { width: 0.7 });

  // residual calibration -> final site probability
  L.arrow(R, residual.ports.right, output.ports.left, { width: 0.7 });

  // base site logit bypass: base branch -> output (noisy-OR at site level)
  L.arrow(R, [147, 28], [478, 119], {
    via: [[147, 16], [478, 16]],
    width: 0.7, dash: '3 2', stroke: '#E64B35', headStyle: 'open', radius: 3,
  });
  L.text(R, 312, 10, 'base site logit (noisy-OR)', {
    size: 6, anchor: 'middle', valign: 'bottom', color: '#E64B35',
  });

  // segmentation summary bypass: segmentation branch -> residual calibration MLP
  L.arrow(R, [147, 168], [384, 172], {
    via: [[147, 190], [384, 190]],
    width: 0.7, dash: '3 2', stroke: '#00A087', headStyle: 'open', radius: 3,
  });
  L.text(R, 265, 186, 'segmentation summary', {
    size: 6, anchor: 'middle', valign: 'bottom', color: '#00A087',
  });

  // position-contrast summary: bag mean/std -> residual calibration MLP
  L.arrow(R, [147, 268], [414, 172], {
    via: [[147, 290], [414, 290]],
    width: 0.7, dash: '3 2', stroke: '#7B5EA7', headStyle: 'open', radius: 3,
  });
  L.text(R, 280, 294, 'contrast summary (bag mean/std)', {
    size: 6, anchor: 'middle', valign: 'top', color: '#4B3475', role: 'annotation',
  });

  // clarifying annotation
  L.text(R, 266, 110, 'permutation-equivariant', {
    size: 6, anchor: 'middle', valign: 'bottom', color: C.mid,
  });
}
