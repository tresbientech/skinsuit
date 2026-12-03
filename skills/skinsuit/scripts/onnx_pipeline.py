"""The spaCy pipeline of the parser runtime, with the encoder of en_core_web_trf as an ONNX file.

scripts/export_model.py writes the model folder that load reads: the pipeline data, and
transformer/encoder.onnx next to transformer/pieces.msgpack.
"""

from collections import defaultdict
from pathlib import Path

from curated_tokenizers import ByteBPEProcessor
import numpy as np
import onnxruntime as ort
import spacy
from spacy.language import Language
from spacy.tokens import Doc
from spacy.util import minibatch, registry
import srsly
from thinc.api import Model, Ragged

# Spans of similar length share a batch, which pads less. The value was measured.
SPAN_BUCKET = 16
INTRA_OP_THREADS = 4
# The names that scripts/export_model.py writes into the model folder.
FACTORY = 'skinsuit_onnx_encoder'
LISTENER = 'skinsuit.OnnxListener.v1'
ENCODER_FILE = 'encoder.onnx'
PIECES_FILE = 'pieces.msgpack'


@Language.factory(FACTORY)
def make_encoder(nlp, name, stride: int, window: int, span_batch_size: int, padding_idx: int):
    Doc.set_extension('skinsuit_vectors', default=None, force=True)
    return Encoder(stride, window, span_batch_size, padding_idx)


class Encoder:
    def __init__(self, stride, window, span_batch_size, padding_idx):
        self.stride = stride
        self.window = window
        self.span_batch_size = span_batch_size
        self.padding_idx = padding_idx

    def from_disk(self, path, exclude=()):
        pieces = srsly.read_msgpack(path / PIECES_FILE)
        self.tokenizer = ByteBPEProcessor(pieces['vocab'], pieces['merges'])
        self.bos = self.tokenizer.piece_id('<s>')
        self.eos = self.tokenizer.piece_id('</s>')
        settings = ort.SessionOptions()
        settings.intra_op_num_threads = INTRA_OP_THREADS
        settings.inter_op_num_threads = 1
        settings.add_session_config_entry('session.intra_op.allow_spinning', '0')
        self.session = ort.InferenceSession(str(path / ENCODER_FILE), settings, providers=['CPUExecutionProvider'])
        return self

    def tokenize(self, doc):
        pieces = [self.bos]
        lengths = []
        previous_space = ''
        for token in doc:
            ids = [] if token.is_space else self.tokenizer.encode_as_ids(previous_space + token.text)
            pieces.extend(ids)
            lengths.append(len(ids))
            previous_space = token.whitespace_
        pieces.append(self.eos)
        return pieces, np.asarray(lengths, dtype='int32')

    def run_encoder(self, spans):
        for batch in minibatch(spans, size=self.span_batch_size):
            padded = np.full((len(batch), max(map(len, batch))), self.padding_idx, dtype='int64')
            for i, span in enumerate(batch):
                padded[i, :len(span)] = span
            encoded, = self.session.run(None, {'input_ids': padded})
            for output, span in zip(encoded, batch):
                yield output[:len(span)]

    def encode(self, spans):
        buckets = defaultdict(list)
        for i, span in enumerate(spans):
            buckets[len(span) // SPAN_BUCKET].append((i, span))
        ordered = [None] * len(spans)
        for bucket in buckets.values():
            indices, pieces = zip(*bucket)
            for i, features in zip(indices, self.run_encoder(pieces)):
                ordered[i] = features
        return iter(ordered)

    def stitch(self, windows):
        # spaCy averages the vectors in both copies of each overlap.
        for previous, current in zip(windows, windows[1:]):
            overlap = min(self.window - self.stride, len(current))
            current[:overlap] = (previous[self.stride:] + current[:overlap]) * 0.5
        return np.concatenate([window[:self.stride] for window in windows])

    def annotate(self, docs):
        tokens = [self.tokenize(doc) for doc in docs]
        spans = [[pieces[i:i + self.window] for i in range(0, len(pieces), self.stride)]
                 for pieces, _ in tokens]
        features = self.encode([span for windows in spans for span in windows])
        for doc, (_, lengths), windows in zip(docs, tokens, spans):
            vectors = self.stitch([next(features) for _ in windows])
            # Boundary pieces have encoder vectors but no corresponding spaCy tokens.
            doc._.skinsuit_vectors = Ragged(vectors[1:-1], lengths)

    def __call__(self, doc):
        self.annotate([doc])
        return doc

    def pipe(self, docs, batch_size):
        for batch in minibatch(docs, size=batch_size):
            self.annotate(batch)
            yield from batch


def listener_forward(model, docs, is_train):
    return [model.get_ref('pooling').predict(doc._.skinsuit_vectors) for doc in docs], None


@registry.architectures(LISTENER)
def make_listener(width: int, pooling: Model):
    # The saved head model includes the original listener, its wrapper and pooling.
    wrapper = Model('with_ragged_last_layer', listener_forward, layers=[pooling])
    return Model('last_transformer_layer_listener', listener_forward, dims={'nO': width},
                 layers=[wrapper], refs={'pooling': pooling})


def load(model_dir):
    return spacy.load(Path(model_dir))
