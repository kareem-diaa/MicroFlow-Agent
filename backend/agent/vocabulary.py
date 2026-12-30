"""The words of a question that a language model may see. Every other word is hidden, so an unknown name is hidden too.

Names of people and businesses do not belong here. When the model misses a word it needs, add the word, not a rule.
"""
from __future__ import annotations

import re

ENGLISH = set("""
a about above accept account act actual add advance advice advisor afford after again against ago agree ahead all allow almost alone already also always am amount an and
another answer any anyone anything app application apply approve april are around as ask at august autumn available average avoid away back bad balance bank based be because become
been before begin behind being below best better between big biggest bill billing blocked borrow both bring budget buffer build business buy by calculate call can cancel cannot cant car
card careful case cases cash cause change charge cheap cheaper cheapest cheaply check cheque choice choose clear client close coming common company compare confirm contract cost could count
couple cover create credit crisis currency current customer cut daily damage danger data date day deal debt december decide decision decrease deduct delay delete deliver delivery deposit
detail did didnt difference different digital discount do document does doesnt dont done double down draft drop due during each earlier early earn easy effect egp eid eight eighty eleven
else email employee empty end enough equipment even ever every everyone everything example excel expect expense expensive explain extend extension extra face factor factoring fail
fair far fast february fee feb few fifteen fifty figure file fill final finance financing find fine finish first five fix fixed flow for forecast forget forty forward four free friday
from full fund future gap get getting give go going gone good got grade great group grow growth had half happen happening hard has have he hello help her here hey hi high higher highest
him his hold holiday hope hour how hundred i idea if ignore im important impossible improve in income increase inflow inform information instalment installment instapay instead
insurance interest into inventory invest invoice is isnt issue it item its january job july june just keep kind know large larger largest last late later latest least leave left lend
lender less let letter level like likely limit list little loan long longer look lose loss lot low lower lowest machine made main make manage manager many march margin market material
maximum may maybe me mean meet message method might million minimum minus miss missing model moment monday money month monthly more most move mr much must my name need negative
never new next nine ninety no nobody normal not note nothing november now number obligation october of off offer office often ok okay old on once one only open opinion opportunity option
or order other our out outflow over overdraft overdue owe own owner paid part partial partner past pay payer paying payment paymob payroll pdf penalty pending people per percent
percentage perhaps period permission person phone plan please point policy poor positive possible postpone pound prefer prepare present price prioritise prioritize priority
probability problem process product profit project promise provider purchase put quarter question quick quickly quiet raise ramadan rank rate rather rating ratio raw reach read readiness ready
real really reason receipt receive recommend record reduce refund refuse reject reliable remaining remember remind reminder rent repay repayment replace reply report request require
reserve rest result return revenue review right rise risk risky rule run running safe safely safer safest safety said salary sale same saturday save saving say schedule score season
second secure see seem sell send sent september serious seven seventy several share she short shortage shortfall should show sign simple since situation six sixty slow small smaller
smallest so solution solve some someone something soon sorry spend spending spent split stable staff start state statement status stay still stock stop store strategy stress
strong stronger strongest struggle such suggest sunday supplier supply support sure survive system take tax tell ten term test than thank thanks that the their them then there these they
thing think thirty this those though thousand three through thursday time tired to today together told tomorrow tonight too tool top total track transaction transfer trust try
tuesday turn turnover twelve twenty twice two type unable under understand unpaid until up update upload urgent us use useful usually value vat very wait waiting want was way we weak
weaker weakest wednesday week weekly well went were what whatsapp when where whether which while who whole why will win winter wish with within without wont word work worker
worried worry worse worst worth would write wrong year yearly yes yesterday yet you your zero oven summer spring advise instruction rules simplified threshold runway runout
approval official officially qualify eligible competitor competition advert advertisement advertise match game everybody somebody anybody nothing none otherwise
instead guarantee certain certainly certainty doubt trust believe proof prove evidence mistake error accurate accuracy exact exactly correct
incorrect true false real estimate prediction renew renewal cancel cancelled agreement partner investor investment subsidy inflation dollar
exchange weather news song story joke recipe write poem draw picture translate hire fire employee manager accountant lawyer
consultant committee government ministry authority register registration licence license permit inspection fine penalty legal illegal rent landlord repair
maintenance fuel transport shipping customs import export wholesale retail discount promotion marketing website facebook online offline machine equipment
postpone delay hold extend shorten finish complete continue restart begin stop pause urgent important serious dangerous possible impossible
likely unlikely probably maybe option choice alternative solution method step reason purpose goal target limit maximum minimum total
sum difference compare comparison versus rather prefer yesterday today tomorrow morning evening night noon weekend daily weekly monthly
yearly quarterly annual deadline calendar appointment meeting
delayed agrees refuses refused debtor creditor receivable payable liquidity solvent insolvent bankrupt bankruptcy broke emergency electricity water gas wage wages bonus branch warehouse truck van
shop customers' oweing afraid explain huawei cloud maas microflow egypt egyptian arabic english language translate chase collect collection phase
""".split())

ARABIC = set("""
أنا انا إحنا احنا انت إنت انتي هو هي هم ده دي دول كده كدا هنا هناك اللي مين مينا؟ إيه ايه ليه إزاي ازاي امتى إمتى فين كام قد أد هل لو إذا اذا لما عشان علشان بس كمان برضه يعني طب طيب
في فى من على علي عن مع عند بعد قبل بين لحد حتى غير زي أو او و لا مش ما ولا أيوه ايوه نعم آه كل بعض حد حاجة حاجه حاجات واحد واحدة اتنين تلاتة ثلاثة أربعة اربعة خمسة ستة سبعة تمانية
ثمانية تسعة عشرة عشر عشرين تلاتين ثلاثين أربعين خمسين ستين سبعين تمانين تسعين مية مئة ميت ألف الف آلاف مليون نص ربع تلت ضعف أول اول تاني ثاني تالت آخر اخر أكتر اكتر أقل اقل أكبر اكبر أصغر اصغر
أحسن احسن أفضل افضل أرخص ارخص أغلى اغلى أسرع اسرع كتير قليل شوية كبير كبيرة صغير صغيرة جديد جديدة قديم قديمة تانية مهم مهمة صعب سهل ممكن لازم ضروري محتاج محتاجة عايز عايزة عاوز نفسي
أقدر اقدر قدر يقدر نقدر مقدرش أعمل اعمل عمل يعمل نعمل بعمل معمول أقول قول قال قالي أعرف اعرف عرف يعرف معرفش فهم أفهم افهم شرح اشرح وضح ساعد مساعدة أسأل اسأل سؤال جواب رد
أشوف شوف شاف يشوف خد آخد اخد ياخد ناخد اديني إدي ادي يدي هات جيب يجيب جاب جه جاي جاية جايين ييجي راح يروح رايح فضل يفضل فاضل باقي باقية بقى يبقى حصل يحصل بيحصل كان يكون كانت تكون
فلوس فلوسي مال مبلغ مبالغ جنيه جنيهات جم كاش نقدي نقدية سيولة رصيد رصيدي حساب حسابات حسابي بنك بنوك بنكي تحويل تحويلات حول محفظة خزنة ميزانية دخل داخل خارج خرج يدخل يخرج إيراد ايراد إيرادات ايرادات
مصروف مصاريف مصروفات مرتب مرتبات أجور اجور إيجار ايجار كهربا كهرباء مية مياه غاز تأمين تأمينات ضريبة ضرائب ضريبي ضريبية قسط أقساط اقساط دين ديون مديون مديونية سلف سلفة استلف قرض قروض
تمويل تمويلات تخصيم فايدة فائدة فوايد تكلفة تكلف يكلف بكام سعر أسعار اسعار ربح أرباح ارباح مكسب خسارة خسران خسر كسبان كسب هامش خصم خصومات عرض عروض
عميل عملاء زبون زباين زبائن مورد موردين تاجر شركة شركات محل محلات مصنع مخبز مطعم فندق مدرسة مستشفى شغل شغلي بيزنس مشروع نشاط فرع مخزن بضاعة بضايع منتج منتجات خامات دقيق سكر ماكينة فرن عربية
فاتورة فواتير الفواتير إيصال ايصال وصل كشف كشوف شيك شيكات عقد عقود طلب طلبات أوردر اوردر رسالة رسايل رسائل تذكير فكر أفكر افكر يفكر ابعت أبعت بعت يبعت اتبعت اتبعتت مبعوت وصلت يوصل استلم استلمت
دفع يدفع أدفع ادفع ندفع دفعت مدفوع مدفوعة بيدفع بيدفعوا سدد سداد يسدد تحصيل حصل أحصل يحصل تأخير تأخر اتأخر اتاخر يتأخر يتاخر هيتأخر متأخر متاخر متأخرة متأخرين متاخرين أجل اجل تأجيل يأجل أأجل ميعاد معاد مواعيد
موعد استحقاق مستحق مستحقات وقت بدري دلوقتي النهارده النهاردة بكرة بكره امبارح إمبارح يوم أيام ايام يومين أسبوع اسبوع أسبوعين اسبوعين أسابيع اسابيع شهر شهرين شهور أشهر سنة سنين سنوي شهري أسبوعي اسبوعي
السبت سبت الأحد الاحد حد الاتنين التلات الأربع الاربع الخميس خميس الجمعة جمعة يناير فبراير مارس أبريل ابريل مايو يونيو يوليو أغسطس اغسطس سبتمبر أكتوبر اكتوبر نوفمبر ديسمبر رمضان عيد صيف شتا موسم
خطة خطط حل حلول قرار قرارات اختيار اختيارات اختار أختار مقارنة قارن فرق بديل بديلة فكرة نصيحة انصح أنصح رأي رأيك اقتراح اقترح أحل احل يحل أنقذ انقذ إنقاذ انقاذ اتصرف أتصرف مشكلة مشاكل أزمة ازمة
خطر خطير خطورة احتمال احتمالات آمن امن أمان امان خايف خوف قلقان قلق متوقع توقع توقعات يتوقع نسبة نسب درجة درجات تقييم تقييمي ائتمان ائتماني ائتمانية مؤشر سبب أسباب اسباب نتيجة نتايج زاد يزيد زيادة قل يقل
يقلل بيقلل يرفع يحسن أحسن حسن نقص ناقص ناقصة عجز كفاية كافي يكفي يكفيني خلص يخلص هيخلص هتخلص بيخلص تخلص تنفد نفد ينفد تكفي ينقص ثابت ثابتة متغير متذبذب احتياطي
دفعليش مدفعليش مدفعوش دفعولي بيدفعلي رسمي رسمية معتمد معتمدة متأكد متاكد متأكدة أكيدة مضمون مضمونة ضمان تواريخ تاريخ منافس منافسين منافسة إعلان اعلان
إعلانات اعلانات تسويق دعاية أغنية اغنية قصة نكتة طقس جو ماتش مباراة دولار يورو ذهب بورصة تضخم حكومة
وزارة رخصة تجديد سجل تفتيش غرامة قانون محامي أستلف استلف يستلف نستلف استلاف سلفة أستنى استنى يستنى نستنى
أصبر اصبر أأجل اؤجل تأجيل أسدد اسدد أرجع ارجع يرجع أوقف اوقف وقف أكمل اكمل كمل نكمل أبدأ
ابدأ يبدأ نبدأ بداية نهاية خدت أخدت اخدت خدنا أدي ادي عملت معملتش ماعملتش معملناش عملنا هعمل هنعمل
بنعمل قلت قالوا بيقول بتقول هيقول سألت بيسأل عرفت هعرف فهمت مفهمتش شفت هشوف جبت هجيب رحت هروح
كلهم كلنا كله كلها لكل بكل معظم أغلب اغلب نصهم حوالي تقريبا بالظبط بالكامل لوحده لوحدي بدالي مكاني
معايا معاك معاه عندي عندك عنده ليا ليك ليه عليا عليك عليه فيها فيه فيهم منها منه منهم
بيها بيه طب طيب يعني أصلا اصلا برضو كمان لسه خالص جدا أوي اوي بسرعة ببطء فجأة عادي
عادية واضح واضحة مفهوم صح صحيح غلط خطأ دقيق دقيقة دقة إثبات اثبات دليل سند يناسب
مناسب مناسبة ينفع بينفع ينفعش مينفعش يستاهل يستحق يحتاج بيحتاج نحتاج يكمل يغطي بيغطي يزود بيزيد زيادة
ينزل بينزل نازل يطلع هيطلع نزل وصل يوصل هوصل وضع وضعي حالة حالتي موقف موقفي مشكلة
مشاكل أزمة ازمة سبب نتيجة نتايج هدف خطوة خطوات طريقة طرق حاجتين مرتين امضي إمضاء امضاء توقيع يمضي
أوقع اوقع كهربا غاز فرن أفران ماكينة ماكينات عربية بنزين صيانة تصليح إيجار نقل شحن جمارك استيراد
تصدير جملة قطاعي
محدش رفضوا وافقوا وافقوش موافقوش أسوأ اسوأ وافق يوافق موافق موافقة اتوافق أوافق رفض يرفض اترفض مرفوض مستني مستنية انتظار استنى اعتماد إلغاء الغي ألغي إرسال ارسال مستشار محاسب مدير صاحب موظف موظفين عمال عامل ناس شخص
بيع مبيعات أبيع ابيع يبيع باع شراء اشتري أشتري يشتري اشترى سوق منافس طاقة نظام تطبيق برنامج بيانات بياناتي معلومات رقم أرقام ارقام عدد إجمالي اجمالي مجموع صافي متوسط ليا ليك ليهم عليا عليك عليه عليهم عليها معايا معاك معاه بتاع بتاعي بتاعتي بتوع
أهلا اهلا السلام سلام عليكم صباح مساء الخير خير شكرا شكرًا لوسمحت سمحت فضلك أرجوك ارجوك تمام ماشي حاضر أكيد اكيد يمكن غالبا دايما أبدا ابدا مرة مرات تجاهل قواعد تعليمات اكتب أكتب كتب احسب أحسب حسب
التزام التزامات جاهز جاهزة خالص أصلا اصلا لسه لسة خلاص كلهم كله كلها نفس حوالي تقريبا بالظبط ورق عمولة غرامة جزء جزئي كامل كاملة طوارئ إلكتروني الكتروني فودافون؟ انستاباي رفع أرفع ارفع رفعت أنهي انهي مدفعتش مدفعش بيدفعش مبيدفعش هيدفعوا بيدفعولي ينفع نافع كلم أكلم اكلم اتصل ازود أزود اسحب سحب إيداع ايداع
""".replace("؟", " ").split()) - {"مينا", "فودافون"}

_PREFIXES = ("وال", "بال", "فال", "كال", "لل", "ال", "هي", "هت", "هن", "بي", "بت", "بن", "وب", "وه", "و", "ف", "ب", "ل", "ه", "ح", "م", "ي", "ت", "ن", "ا", "أ")
_SUFFIXES = ("هاش", "كش", "تش", "وش", "ناش", "ين", "ات", "هم", "ها", "نا", "كم", "وا", "تي", "ني", "ة", "ه", "ك", "ي", "ت", "ش", "ا")
_TASHKEEL = re.compile(r"[\u064B-\u0652\u0640]")


def known(word: str) -> bool:
    """True when the word, or its simple stem, is on the list."""
    w = _TASHKEEL.sub("", word.lower().replace("’", "'"))
    if re.match(r"[\u0600-\u06FF]", w):
        return _arabic(w)
    bare = w.replace("'", "")
    if bare in ENGLISH:
        return True
    w = w.removesuffix("'s").removesuffix("'")
    stems = [w] + [w.removesuffix(e) + tail for e, tail in (("ies", "y"), ("es", ""), ("s", ""), ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e"), ("ly", ""), ("est", "")) if w.endswith(e)]
    stems += [s[:-1] for s in stems[1:] if len(s) > 3 and s[-1:] == s[-2:-1]]  # "dropped" -> "drop"
    return any(s in ENGLISH for s in stems)


def _arabic(w: str) -> bool:
    if w in ARABIC:
        return True
    starts = {w} | {w[len(p):] for p in _PREFIXES if w.startswith(p)}
    for start in starts:
        for stem in {start} | {start[: -len(s)] for s in _SUFFIXES if start.endswith(s)}:
            shortest = 4 if start != w and stem != start else 3  # both ends removed: a short rest proves nothing ("بيومي" is a name)
            if len(stem) >= shortest and (stem in ARABIC or stem + "ة" in ARABIC):
                return True
    return False
