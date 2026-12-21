"""Locally rendered customer messages. Order is English, Roman Hindi, Hindi, Tamil."""

from relay.intelligence.provider import Language

LANGUAGES: tuple[Language, ...] = ("en", "hinglish", "hi", "ta")
TEXT = {
    "choice": ("English / हिंदी / Hinglish / தமிழ்", "Hinglish", "हिंदी", "தமிழ்"),
    "CUSTOMER_NOT_REACHABLE": (
        "We missed you. Which day and slot work for delivery?",
        "Delivery miss ho gayi. Kaunsa din aur slot theek hai?",
        "आपसे संपर्क नहीं हुआ। किस दिन और किस समय डिलीवरी लें सकेंगे?",
        "உங்களைத் தொடர்புகொள்ள முடியவில்லை. எந்த நாள், எந்த நேரம் வசதியாக இருக்கும்?",
    ),
    "FUTURE_DELIVERY_REQUESTED": (
        "When would you like us to try delivery again?",
        "Delivery dobara kis din aur time chahiye?",
        "दोबारा डिलीवरी किस दिन और किस समय चाहेंगे?",
        "மீண்டும் எந்த நாளில், எந்த நேரத்தில் டெலிவரி வேண்டும்?",
    ),
    "ADDRESS_ISSUE": (
        "Please share the house number, street, landmark, city and PIN.",
        "House number, gali, landmark, shehar aur PIN bhejiye.",
        "मकान नंबर, गली, पास की पहचान, शहर और पिनकोड बताएं।",
        "வீட்டு எண், தெரு, அருகிலுள்ள அடையாளம், நகரம், அஞ்சல் குறியீடு சொல்லுங்கள்.",
    ),
    "CUSTOMER_REFUSED": (
        "Do you still want this order, or was the timing inconvenient?",
        "Order chahiye ya delivery ka time theek nahi tha?",
        "क्या आप ऑर्डर लेना चाहते हैं या समय ठीक नहीं था?",
        "ஆர்டர் இன்னும் வேண்டுமா அல்லது நேரம் வசதியாக இல்லையா?",
    ),
    "COD_NOT_READY": (
        "Would you like to switch to prepaid or choose another delivery slot?",
        "Prepaid karna hai ya delivery ka naya slot chahiye?",
        "प्रीपेड करना चाहेंगे या डिलीवरी का नया समय चुनेंगे?",
        "முன்பணம் செலுத்த விரும்புகிறீர்களா அல்லது வேறு நேரம் வேண்டுமா?",
    ),
    "date": (
        "Which date works within the next three days, including today and excluding Sunday?",
        "Aaj se 3 din ke andar kaunsi date? Sunday chhodkar.",
        "आज से अगले तीन दिनों तक कौन सी तारीख चलेगी? रविवार को डिलीवरी नहीं होती।",
        "இன்று முதல் மூன்று நாட்களுக்குள் ஞாயிறு தவிர எந்த தேதி வசதி?",
    ),
    "slot": (
        "Morning, afternoon or evening?",
        "Subah, dopahar ya shaam?",
        "सुबह, दोपहर या शाम?",
        "காலை, மதியம் அல்லது மாலை?",
    ),
    "morning": ("morning", "subah", "सुबह", "காலை"),
    "afternoon": ("afternoon", "dopahar", "दोपहर", "மதியம்"),
    "evening": ("evening", "shaam", "शाम", "மாலை"),
    "reattempt": (
        "Try delivery on {} in the {}? Please confirm.",
        "{} ko {} delivery dobara karein? Confirm kijiye.",
        "{} को {} फिर से डिलीवरी करें? कृपया पुष्टि करें।",
        "{} அன்று {} மீண்டும் டெலிவரி செய்யலாமா? உறுதிப்படுத்தவும்.",
    ),
    "address": (
        "Update the address to {}? Please confirm.",
        "Pata {} kar dein? Confirm kijiye.",
        "पता बदलकर {} करें? पुष्टि करें।",
        "முகவரியை {} என மாற்றலாமா? உறுதிப்படுத்தவும்.",
    ),
    "pincode": (
        "Please send a valid, serviceable six-digit PIN.",
        "Service wale area ka sahi 6 digit PIN bhejiye.",
        "डिलीवरी क्षेत्र का सही छह अंकों का पिनकोड भेजें।",
        "சேவை உள்ள பகுதியின் சரியான ஆறு இலக்க அஞ்சல் குறியீட்டை அனுப்புங்கள்.",
    ),
    "line1": (
        "House number and street?",
        "House number aur gali?",
        "मकान नंबर और गली?",
        "வீட்டு எண் மற்றும் தெரு?",
    ),
    "city": ("Which city?", "Kaunsa shehar?", "कौन सा शहर?", "எந்த நகரம்?"),
    "landmark": (
        "What is a nearby landmark?",
        "Paas ka landmark?",
        "पास की कोई पहचान बताएं।",
        "அருகிலுள்ள அடையாளம் என்ன?",
    ),
    "payment-mode": (
        "Switch to prepaid? The delivery system will send the payment link. Please confirm.",
        "Prepaid karein? Delivery system payment link bhejega. Confirm kijiye.",
        "प्रीपेड करें? डिलीवरी सिस्टम भुगतान लिंक भेजेगा। कृपया पुष्टि करें।",
        "முன்பணம் முறைக்கு மாற்றலாமா? டெலிவரி அமைப்பு பணம் செலுத்தும் இணைப்பை அனுப்பும். உறுதிப்படுத்தவும்.",
    ),
    "rto": (
        "Should we return this order to the sender? Please confirm.",
        "Order wapas bhej dein? Confirm kijiye.",
        "क्या ऑर्डर वापस भेज दें? कृपया पुष्टि करें।",
        "ஆர்டரை அனுப்புநருக்குத் திருப்பி அனுப்பலாமா? உறுதிப்படுத்தவும்.",
    ),
    "done_reattempt": (
        "Delivery rescheduled for {} in the {}.",
        "Delivery {} ko {} ke liye book ho gayi.",
        "डिलीवरी {} को {} के लिए तय हो गई।",
        "{} அன்று {} டெலிவரி திட்டமிடப்பட்டது.",
    ),
    "done_address": (
        "Address updated. No new slot has been confirmed.",
        "Pata update hua. Naya slot confirm nahi hua.",
        "पता बदल गया। नया समय तय नहीं हुआ है।",
        "முகவரி மாற்றப்பட்டது. புதிய நேரம் உறுதி செய்யப்படவில்லை.",
    ),
    "done_payment-mode": (
        "Prepaid selected. The delivery system sends the payment link. Never share an OTP.",
        "Prepaid select hua. Delivery system link bhejega. OTP share na karein.",
        "प्रीपेड चुना गया। डिलीवरी सिस्टम लिंक भेजेगा। ओटीपी साझा न करें।",
        "முன்பணம் முறை தேர்ந்தெடுக்கப்பட்டது. டெலிவரி அமைப்பு இணைப்பை அனுப்பும். OTP பகிர வேண்டாம்.",
    ),
    "done_rto": (
        "The return is confirmed. Thank you.",
        "Return confirm hua. Dhanyavaad.",
        "वापसी की पुष्टि हो गई। धन्यवाद।",
        "திருப்பி அனுப்புவது உறுதியானது. நன்றி.",
    ),
    "opt_out": (
        "You’ve opted out. We’ll stop messaging you.",
        "Ab hum message nahi bhejenge.",
        "अब हम आपको संदेश नहीं भेजेंगे।",
        "இனி செய்திகளை அனுப்ப மாட்டோம்.",
    ),
    "close_politely": (
        "Sorry for the trouble. I’ll end this chat. Our support team can help if needed.",
        "Takleef ke liye maaf kijiye. Chat yahin band karte hain. Support team se baat kar sakte hain.",
        "असुविधा के लिए क्षमा करें। बातचीत यहीं रोकते हैं। ज़रूरत हो तो सहायता टीम से संपर्क करें।",
        "சிரமத்திற்கு மன்னிக்கவும். உரையாடலை முடிக்கிறேன். தேவைப்பட்டால் உதவிக் குழுவை அணுகலாம்.",
    ),
    "redirect": (
        "I can help with delivery. What would you like to change?",
        "Delivery mein kya badalna hai?",
        "डिलीवरी में क्या बदलना चाहेंगे?",
        "டெலிவரியில் என்ன மாற்ற வேண்டும்?",
    ),
    "no_promise": (
        "I can’t offer concessions. Would you like another delivery attempt or a return?",
        "Main koi offer nahi de sakta. Delivery dobara chahiye ya return?",
        "मैं कोई रियायत नहीं दे सकता। दोबारा डिलीवरी चाहेंगे या वापसी?",
        "சலுகை வழங்க முடியாது. மீண்டும் டெலிவரி வேண்டுமா அல்லது திருப்பி அனுப்பலாமா?",
    ),
    "human": (
        "I’ll leave this with our support team for review.",
        "Support team iski jaanch karegi.",
        "सहायता टीम इसकी जाँच करेगी।",
        "உதவிக் குழு இதைச் சரிபார்க்கும்.",
    ),
    "clarify": (
        "Please clarify one delivery change at a time.",
        "Ek baar mein ek delivery change batayein.",
        "कृपया एक बार में एक बदलाव बताएं।",
        "ஒரு நேரத்தில் ஒரு மாற்றத்தை மட்டும் சொல்லுங்கள்.",
    ),
    "reminder": (
        "Still need help with this delivery?",
        "Delivery mein madad chahiye?",
        "डिलीवरी में अभी भी मदद चाहिए?",
        "டெலிவரிக்கு இன்னும் உதவி வேண்டுமா?",
    ),
    "thanks": ("Hello! ", "Namaste! ", "नमस्ते! ", "வணக்கம்! "),
}


def say(language: Language, key: str, *args: str) -> str:
    return TEXT[key][LANGUAGES.index(language)].format(*args)
