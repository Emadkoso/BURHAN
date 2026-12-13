# Python Quickstart

## English

Install from a repository checkout:

```bash
pip install .
```

Create a deterministic local Brain and inspect its decision:

```python
from sentience import Brain

brain = Brain(personality="cautious guard")
brain.observe("a player approaches with a sword drawn")
decision = brain.think()
print(decision)
brain.act(decision)
print(brain.audit_trail())
```

The quickstart uses a small deterministic keyword policy. `think()` returns an
action, confidence, reasoning, and evidence. `act()` marks the decision as
handed to your application; it does not move a game character. The audit trail
is ordered and contains no timestamps, so the same input produces the same
decision.

Run the interactive terminal demo with `python -m sentience.demo`.

## العربية

من نسخة محلية للمستودع، ثبّت الحزمة:

```bash
pip install .
```

أنشئ عقلًا محليًا وحتميًا وافحص قراره:

```python
from sentience import Brain

brain = Brain(personality="cautious guard")
brain.observe("a player approaches with a sword drawn")
decision = brain.think()
print(decision)
brain.act(decision)
print(brain.audit_trail())
```

يستخدم مثال البدء سياسة بسيطة وحتمية تعتمد على كلمات مفتاحية. يعيد
`think()` الفعل والثقة والتفسير والأدلة. تسجل `act()` تسليم القرار إلى
تطبيقك ولا تحرك شخصية اللعبة. سجل التدقيق مرتب ولا يحتوي طوابع زمنية، لذلك
يعطي الإدخال نفسه القرار نفسه. شغّل العرض التفاعلي بواسطة
`python -m sentience.demo`.
