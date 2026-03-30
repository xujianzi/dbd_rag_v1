from transformers import AutoTokenizer, AutoModel
import torch

model_name = "BAAI/bge-small-zh-v1.5"
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = AutoModel.from_pretrained(model_name)

text = "陷阱杀手有什么技能"

# ① Tokenizer
encoded = tokenizer(text, return_tensors="pt")
# input_ids shape: (1, L)  ← batch=1, L个token

# ② + ③ 过模型
with torch.no_grad():
    output = model(**encoded)

# output.last_hidden_state shape: (1, L, 512)
#   batch=1, L个token位置, 每个位置512维

# ④ 两种pooling：

# CLS pooling（取第0个token）
cls_vec = output.last_hidden_state[:, 0, :]   # shape: (1, 512)

# Mean pooling（本项目用的）
mask = encoded["attention_mask"].unsqueeze(-1)  # (1, L, 1)
mean_vec = (output.last_hidden_state * mask).sum(1) / mask.sum(1)
# shape: (1, 512)

# ⑤ L2 归一化
import torch.nn.functional as F
vec = F.normalize(mean_vec, p=2, dim=1)   # shape: (1, 512)
# 最终：512 维向量