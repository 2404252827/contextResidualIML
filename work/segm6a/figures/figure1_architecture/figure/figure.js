// Hero: none, block diagram of the model architecture.
export const figure = { width: 180, height: 100, name: 'figure1_architecture' };

export default function draw(F, L) {
  const C = L.STYLE.color;
  L.STYLE.text.label = 7;
  L.STYLE.text.small = 6;
  const R = F.root;

  const input = L.box(R, 10, 108, 78, 52, 'Site bag\n20 reads × 9 features', {
    fill: '#F3F3F3', stroke: C.mid, r: 4, F, name: 'input',
  });
  const base = L.box(R, 102, 42, 96, 48, 'm6Anet-compatible\nread branch (MLP)', {
    fill: '#FDF0EC', stroke: '#E64B35', r: 4, F, name: 'base',
  });
  const seg = L.box(R, 102, 174, 104, 48, 'Motif + 3-position\nsoft segmentation', {
    fill: '#EAF7F2', stroke: '#00A087', r: 4, F, name: 'seg',
  });
  const transformer = L.box(R, 220, 105, 88, 52, 'Read-context\nTransformer', {
    fill: '#EAF2FA', stroke: '#3C5488', r: 4, F, name: 'transformer',
  });
  const attention = L.box(R, 324, 42, 106, 48, 'Attention pooling +\nmulti-statistic summary', {
    fill: '#EAF2FA', stroke: '#3C5488', r: 4, F, name: 'attention',
  });
  const residual = L.box(R, 324, 174, 106, 48, 'Residual calibration MLP\nΔ = f(site features)', {
    fill: '#EAF2FA', stroke: '#3C5488', r: 4, F, name: 'residual',
  });
  const output = L.box(R, 444, 105, 58, 52, 'Site\nprobability\nσ(base + Δ)', {
    fill: '#EAF2FA', stroke: '#3C5488', r: 4, F, name: 'output',
  });

  // solid forward arrows
  L.arrow(R, input.ports.right, base.ports.left, { width: 0.7 });
  L.arrow(R, input.ports.right, seg.ports.left, { width: 0.7 });
  L.arrow(R, base.ports.right, transformer.ports.left, { width: 0.7 });
  L.arrow(R, seg.ports.right, transformer.ports.left, { width: 0.7 });
  L.arrow(R, transformer.ports.right, attention.ports.left, { width: 0.7 });
  L.arrow(R, transformer.ports.right, residual.ports.left, { width: 0.7 });
  L.arrow(R, attention.ports.bottom, residual.ports.top, { width: 0.7 });
  L.arrow(R, residual.ports.right, output.ports.left, { width: 0.7 });

  // base site logit bypass: base branch -> output (noisy-OR at site level)
  L.arrow(R, [150, 42], [473, 105], {
    via: [[150, 18], [473, 18]],
    width: 0.7, dash: '3 2', stroke: '#E64B35', headStyle: 'open',
  });
  L.text(R, 310, 8, 'base site logit (noisy-OR)', {
    size: 6, anchor: 'middle', valign: 'bottom', color: '#E64B35',
  });

  // segmentation summary bypass: segmentation branch -> residual MLP
  L.arrow(R, [154, 222], [377, 222], {
    via: [[154, 250], [377, 250]],
    width: 0.7, dash: '3 2', stroke: '#00A087', headStyle: 'open',
  });
  L.text(R, 265, 258, 'segmentation summary', {
    size: 6, anchor: 'middle', valign: 'top', color: '#00A087',
  });

  // small clarifying annotations
  L.text(R, 264, 166, 'permutation-equivariant', {
    size: 6, anchor: 'middle', valign: 'top', color: C.mid,
  });
}
