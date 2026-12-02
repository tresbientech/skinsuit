"""Write the model folder of the parser runtime from en_core_web_trf: python3 scripts/export_model.py MODEL_DIR

The folder has the spaCy pipeline without the transformer weights, and the encoder of the
transformer as an ONNX file, next to its pieces: transformer/encoder.onnx and
transformer/pieces.msgpack. The weights of the encoder are INT8 in blocks of 32, the
activations stay FP32, and the word embeddings are INT8 with one scale per row.

It prints the SHA-256 of each file, sorted by path, and of that list: the id of the model.
The packages are in requirements-export.txt.
"""

import argparse
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile

import en_core_web_trf
import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper
from onnxruntime.quantization.matmul_nbits_quantizer import DefaultWeightOnlyQuantConfig, MatMulNBitsQuantizer
import spacy
import srsly
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills' / 'skinsuit' / 'scripts'))
from onnx_pipeline import ENCODER_FILE, FACTORY, LISTENER, PIECES_FILE  # noqa: E402



class LastHiddenLayer(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, input_ids):
        return self.model(input_ids).last_hidden_layer_states


def export_graph(encoder, filename):
    ids = torch.tensor([[0, 100, 103, 2, 1], [0, 120, 130, 740, 2]], dtype=torch.long)
    with torch.inference_mode():
        torch.onnx.export(LastHiddenLayer(encoder).eval(), (ids,), filename,
                          input_names=['input_ids'], output_names=['last_hidden'],
                          dynamic_axes={'input_ids': {0: 'batch', 1: 'pieces'},
                                        'last_hidden': {0: 'batch', 1: 'pieces'}},
                          opset_version=17, dynamo=False)


def quantize_embeddings(model):
    graph = model.graph
    node = next(n for n in graph.node if n.name == '/model/embeddings/inner/word_embeddings/Gather')
    weights, ids = node.input
    initializer = next(t for t in graph.initializer if t.name == weights)
    rows = numpy_helper.to_array(initializer)
    # Each vocabulary row has its own scale because the rows have different ranges.
    scale = np.maximum(np.max(np.abs(rows), axis=1, keepdims=True) / 127, np.finfo('float32').tiny)
    packed = np.rint(rows / scale).clip(-127, 127).astype('int8')
    graph.initializer.remove(initializer)
    graph.initializer.extend([numpy_helper.from_array(packed, weights),
                              numpy_helper.from_array(scale, 'word_embedding_scales')])
    index = list(graph.node).index(node)
    output = node.output[0]
    node.output[0] = 'word_embedding_bytes'
    graph.node.insert(index + 1, helper.make_node('Gather', ['word_embedding_scales', ids], ['word_embedding_scale']))
    graph.node.insert(index + 2, helper.make_node('Cast', ['word_embedding_bytes'], ['word_embedding_float'], to=TensorProto.FLOAT))
    graph.node.insert(index + 3, helper.make_node('Mul', ['word_embedding_float', 'word_embedding_scale'], [output]))


def quantize(source, target):
    # accuracy_level 1 keeps the activations in FP32.
    settings = DefaultWeightOnlyQuantConfig(block_size=32, bits=8, is_symmetric=True,
                                            accuracy_level=1, op_types_to_quantize=('MatMul',))
    quantizer = MatMulNBitsQuantizer(str(source), algo_config=settings)
    quantizer.process()
    model = quantizer.model.model
    quantize_embeddings(model)
    onnx.checker.check_model(model)
    onnx.save(model, target)


def export_pipeline(source, target, transformer):
    shutil.copytree(source, target, ignore=shutil.ignore_patterns('transformer', '__pycache__'))
    cfg = spacy.util.load_config(source / 'config.cfg', interpolate=True)
    span = cfg['components']['transformer']['model']['with_spans']
    padding_idx = cfg['components']['transformer']['model']['padding_idx']
    cfg['system']['gpu_allocator'] = None
    cfg['components']['transformer'] = {'factory': FACTORY, 'stride': span['stride'],
                                        'window': span['window'], 'span_batch_size': span['batch_size'],
                                        'padding_idx': padding_idx}
    for component in ('tagger', 'parser', 'ner'):
        listener = cfg['components'][component]['model']['tok2vec']
        listener['@architectures'] = LISTENER
        del listener['upstream'], listener['grad_factor']
        path = target / component / 'model'
        data = srsly.msgpack_loads(path.read_bytes())
        for attrs in data['attrs']:
            attrs.pop('_state', None)
        path.write_bytes(srsly.msgpack_dumps(data))
    cfg.to_disk(target / 'config.cfg')
    (target / 'transformer').mkdir()
    bpe = transformer.get_ref('piece_encoder').attrs['byte_bpe_processor']
    srsly.write_msgpack(target / 'transformer' / PIECES_FILE, {'vocab': bpe.vocab, 'merges': bpe.merges})


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('model_dir', type=Path)
    args = parser.parse_args()
    nlp = en_core_web_trf.load()
    transformer = nlp.get_pipe('transformer').model
    export_pipeline(Path(en_core_web_trf.__file__).parent / 'en_core_web_trf-3.8.0', args.model_dir, transformer)
    with tempfile.TemporaryDirectory() as temp:
        graph = Path(temp) / 'fp32.onnx'
        export_graph(transformer.get_ref('transformer').shims[0]._model, graph)
        quantize(graph, args.model_dir / 'transformer' / ENCODER_FILE)
    names = sorted(p.relative_to(args.model_dir).as_posix() for p in args.model_dir.rglob('*') if p.is_file())
    manifest = ''.join(f'{hashlib.sha256((args.model_dir / name).read_bytes()).hexdigest()}  {name}\n' for name in names)
    print(manifest, end='')
    print(f'model id: {hashlib.sha256(manifest.encode()).hexdigest()}')


if __name__ == '__main__':
    main()
