提示词已经按 8 批生成，共 996 个 mod。

用法：
1. 打开 prompts/cn_batch_1.txt，把全文作为一次提问发给你的模型。
2. 模型会输出一个 JSON 对象。把输出保存为 data/cn_batch_1.json（UTF-8）。
3. 对其余批次重复，保存为 data/cn_batch_2.json、data/cn_batch_3.json……
4. 全部保存后运行：python scripts\build_final.py
5. 刷新网页即可看到中文名和中文说明；服务会自动重新加载数据。

如果模型输出被截断，运行：
  python scripts\make_cn_prompts.py --batches 16
生成更小的批次后重跑。

如果输出带了 ```json 代码块，保存时去掉代码块标记，只保留 JSON。
