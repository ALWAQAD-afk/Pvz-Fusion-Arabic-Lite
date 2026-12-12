# Arabic Translation Style Guide — PvZ Fusion

Priority order: `localization/ar/glossary_ar.json` > this guide > the model's own habits.

## 1. Voice
- Light Modern Standard Arabic. Short sentences: players read on a phone, shorter wins.
- Effects use the present tense and start with the subject or with «عند / كل / بعد / مقابل كل».
- **Translate meaning, never word order.** If the Arabic reads like a calque of the English, rewrite it as a native player would say it.
- Fixed words: نبتة/نباتات، الزومبي (collective), المسار (lane), الصحة، الدرع، الضرر، معدّل (modifier).
- Keep `{value}`, `{0}`, `%`, numbers and every `<tag>` (including its exact attributes such as `<color=...>`) unchanged from the English source. Never alter tag attributes or add/remove tags.
- **Length limits (phone UI)**: short UI labels (buttons and tabs) MUST be at most **12 characters** (including spaces); zombie names MUST be at most **16 characters**.

## 2. Two-line titles and category labels
Pattern: `<color=#xxxxxx>LABEL:</color>\nTitle`. The same colour must always carry the same label inside a file.

| English | Arabic label |
|---|---|
| Vitalis | الحيوية |
| Glacies | الجليد |
| Hypnos | السحر |
| Ignis | النار |
| Toxicus | السمّ |
| Generalis | عام |

Titles are written without «ال» unless the English title is a definite noun phrase. Keep the same choice for sibling titles in one category.

## 3. Line breaks in JSON
- Correct: `"...</color>\nالتكامل"` (one backslash).
- Wrong: `"...</color>\\nالتكامل"` (two backslashes: the game prints a literal `\n`).
- Copy the line-break pattern of the English value exactly.

## 4. No religious wording
No deity, creed, afterlife, devil, curse or ritual references. Rewrite the meaning, do not just swap the word.

| English | Do not write | Write |
|---|---|---|
| Infernal Heat | حرارة جهنمية | حرارة لاهبة |
| Cursed Flame | لهب ملعون | لهب مشؤوم |
| Shield of Gaia | درع غايا | الدرع الأعظم |
| Blessing effect | تأثير البركة | تأثير الحصانة |
| Resurrection | إحياء | عودة |

## 5. Gold examples (English → Arabic), taken from the approved `abyss_buffs.json`

### 5.1 Sentence patterns (reuse them)
| English pattern | Arabic pattern |
|---|---|
| For each X modifier, ... | مقابل كل معدّل X، ... |
| X increases by {value}% | يزداد / تزداد X بنسبة {value}% |
| has a {value}% chance to ... | له / لها فرصة {value}% لـ ... |
| When / After ... | عند ... / بعد أن ... |
| Every {value} seconds, ... | كل {value} ثانية، ... |
| immune to crush | محصّن ضد السحق |
| takes {value}% increased damage | يتلقى ضررًا أكبر بنسبة {value}% |
| gains {value} points of shield | يكتسب درعًا بقيمة {value} |

### 5.2 Descriptions
| English | Arabic |
|---|---|
| For each Vitalis modifier, plants gain {value}% damage reduction and the Blessing effect is activated. | مقابل كل معدّل حيوية، تتلقى النباتات ضررًا أقل بنسبة {value}% ويُفعَّل تأثير الحصانة. |
| Plants gain {value} points of shield on appearance. | تظهر النباتات ومعها درع بقيمة {value}. |
| Plants with shields gain {value}% damage reduction. | تتلقى النباتات ذات الدرع ضررًا أقل بنسبة {value}%. |
| Plants gain {value} points of shield when damaged. | تكتسب النباتات درعًا بقيمة {value} عند تلقيها الضرر. |
| Defensive plants are now immune to crush. | النباتات الدفاعية محصّنة ضد السحق. |
| When a plant gains a shield, other plants in a 3×3 area gain a {value}% shield. | عندما تكتسب نبتة درعًا، تكتسب النباتات الأخرى ضمن نطاق 3×3 درعًا بنسبة {value}% منه. |
| Healing to plants is no longer limited by their max HP. | لا يتقيّد علاج النباتات بالحد الأقصى لصحتها. |
| The plant with the highest shield is invincible (immune to damage and crush). | النبتة صاحبة أعلى درع في الساحة لا تُقهر (محصّنة ضد الضرر والسحق). |
| Cryo-system plants deal {value}% more damage. | تُلحق النباتات الجليدية ضررًا أكبر بنسبة {value}%. |
| Freeze duration is extended by {value}%. | تطول مدة التجميد بنسبة {value}%. |
| When a plant dies, it freezes nearby zombies for 1s. | عند موت النبتة، تُجمّد الزومبي القريبين منها لمدة ثانية. |
| After being frozen, zombies take {value}% increased damage from the next hit. | بعد أن يتجمّد الزومبي، يتلقى في الضربة التالية ضررًا أكبر بنسبة {value}%. |
| When a zombie is frozen, nearby zombies are inflicted with Chill. | عند تجمّد أي زومبي، يُصاب الزومبي القريبون منه بالإبطاء. |
| Zombies without armor have a {value}% chance to be inflicted with Chill when damaged. | للزومبي غير المدرّع فرصة {value}% لأن يُصاب بالإبطاء عند تلقيه الضرر. |
| Frozen zombies take {value} damage when they thaw. | يتلقى الزومبي المتجمّد ضررًا بقيمة {value} عند زوال التجمّد. |
| Hypnotized zombies deal {value}% more damage when biting zombies of the same type. | يُلحق الزومبي المسحور ضررًا أكبر بنسبة {value}% عند عضّ زومبي من النوع نفسه. |
| Hypnotized zombies have a {value}% chance to hypnotize their target when biting. | للزومبي المسحور فرصة {value}% لسحر هدفه عند العضّ. |
| Zombies gain {value}% bonus HP when hypnotized. | يكتسب الزومبي صحة إضافية بنسبة {value}% عند سحره. |
| When a zombie dies, it has a {value}% chance to revive hypnotized. | عند موت زومبي، تكون له فرصة {value}% ليعود مسحورًا ويقاتل في صفك. |
| Every {value} seconds, a column of hypnotized Mystery-box Zombies is summoned. | كل {value} ثانية، يظهر عمود من زومبي الصندوق الغامض المسحورين ليقاتلوا معك. |
| Enflamed zombies deal {value}% more explosive damage on death. | يزداد ضرر انفجار الزومبي المشتعل عند موته بنسبة {value}%. |
| Cherry explosions now inflict Enflamed. | تُصيب انفجارات الكرز الزومبي بالاشتعال. |
| Jalapeno effects heal plants in the same lane for {value} HP. | عندما يشتعل لهب الفلفل، تستعيد نباتات المسار نفسه {value} من الصحة. |
| Gain 25 Sun every {value} seconds. | احصل على 25 شمسًا كل {value} ثانية. |
| Increases Gloves recharge speed by {value}%. | تزداد سرعة إعادة شحن القفاز بنسبة {value}%. |
| Reduces Seed Packet cost by {value}. | ينخفض سعر بطاقات البذور بمقدار {value}. |
| After 5 levels, increases the Max number of Advanced Fusions by {value} every level. | بعد 5 مراحل، يزداد الحد الأقصى لنباتات الدمج المتقدم بمقدار {value} مع كل مرحلة. |
| Increases Plant Crit Chance by {value}%. | تزداد فرصة الضربة الحرجة لدى النباتات بنسبة {value}%. |
| Modifier Reroll Times +{value}. | +{value} في عدد مرات تحديث المعدّلات. |
| Randomly receive 2 Modifiers you do not already own. | احصل عشوائيًا على معدّلين لا تملكهما. |
| Hold the Slow Mode button to pick it up, allowing you to hit zombies and put them into Stasis. | اضغط مطولًا على زر الوضع البطيء لتلتقطه، ثم اضرب به الزومبي لتوقفهم في الزمن. |
| For every 1 point of poison damage dealt to zombies, heal the plant with the lowest HP percentage by 1 HP. | مقابل كل نقطة ضرر سمّ يتلقاها الزومبي، تستعيد النبتة الأقل نسبة صحة في الساحة نقطة صحة واحدة. |
| Zombies changing lanes are immediately Poisoned and gain 5 Poison points. | الزومبي الذي يغيّر مساره يُسمَّم فورًا ويكتسب 5 نقاط سمّ. |
| Zombies lose {value}% of their max HP per second after 10s of being Poisoned. | بعد 10 ثوانٍ من التسمّم، يفقد الزومبي {value}% من أقصى صحته كل ثانية. |
| Any attack that applies Poison point inflicts Poisoned. | كل هجوم يضيف نقاط سمّ يُصيب الزومبي بالتسمّم أيضًا. |

### 5.3 Titles (the line after the colored label)
| English | Arabic |
|---|---|
| Integration | التكامل |
| Health Boost | تعزيز الصحة |
| Fortitude | الثبات |
| Resilience | الصمود |
| Vigilance | اليقظة |
| Hardened Shell | القشرة المتصلبة |
| Solidarity | التضامن |
| Shield of Gaia | الدرع الأعظم |
| Arctic Wind | رياح القطب |
| Deep Freeze | التجميد العميق |
| Glacial Heart | قلب جليدي |
| Icy Torment | الإنهاك الجليدي |
| Sprawling Winter | شتاء زاحف |
| Cold Snap | موجة برد |
| Echoing Charm | السحر المتردد |
| Fortified Flesh | الجسد المحصّن |
| Enfeebling Bite | العضّة المُضعِفة |
| Resurrection | العودة |
| Final Resonance | الرنين الأخير |
| Conflagration | الحريق الهائل |
| Infernal Heat | حرارة لاهبة |
| Cursed Flame | لهب مشؤوم |
| Blaze Bath | حمّام اللهب |
| Frigid Fire | النار الباردة |
| Solar Eruption | ثوران شمسي |
| Compact Planting | الزراعة الكثيفة |
| Lethal Plague | الطاعون القاتل |
| Overdose | الجرعة الزائدة |

Terms fixed by these examples: Chill = إبطاء (Chilled = مبطأ، as in the glossary)، Frozen = المتجمّد، Freeze = التجميد، Hypnotized = المسحور، Enflamed = المشتعل، Poison = السمّ، Blessing = الحصانة، Jalapeno = لهب الفلفل، Gloves = القفاز، Mallet = المطرقة، Mystery-box Zombie = زومبي الصندوق الغامض، Curse = الشؤم (Cursed = مشؤوم، curse stacks = تراكمات الشؤم)، Ultimate as a plant/zombie name prefix = الفائق، Super as a name prefix = الخارق، "X God" in a plant name = X الأسطوري (for example Ultimate Sun God Cabbage-pult = قاذف ملفوف الشمس الأسطوري الفائق)، Odyssey (究极 category) = الأوديسي vs Travel (旅行) = الرحلة، Leader / Mini-boss (领袖) = قائد / القادة vs Boss = الزعيم / الزعماء. `glossary_ar.json` still wins over this list.

## 6. Frequent mistakes (wrong → right)
- «نباتات نظام التبريد» → «النباتات الجليدية» (never translate "Cryo-system" word for word).
- «زومبي صندوق» → «زومبي الصندوق المفاجئ» (Arabic noun order, not Chinese/English order).
- «الإخراج الدور» → «الدور: مهاجم» («输出» in a role means damage dealer, not "output").
- One category label written two ways inside a file («السمّ:» and «توكسيكوس:»).
- Translating a term differently from `glossary_ar.json` (for example Odyssey must follow the glossary).
- Leaving any Chinese text in a value.
- الأعداد تُكتب «N نقطة صحة» و«ضررًا بقيمة N»، لا «N من الصحة» ولا «N ضرر».

## 7. Checklist before saving a batch
1. Every value translated from the English file, no Chinese left.
2. Glossary terms used exactly; no second variant invented.
3. Placeholders, tags (including attributes) and line breaks identical to the English source; short UI labels ≤ 12 chars; zombie names ≤ 16 chars.
4. No banned wording (section 4).
5. Same label for the same colour across the file.
6. `python3 scripts/qa_check_ar.py && python3 scripts/qa_style_ar.py --only <file>` exits with 0.
