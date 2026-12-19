"""Day 1 — Arabic Foundations: Alphabet & Basic Sounds."""

LESSON = {
    "day_number": 1,
    "lesson_order": 1,
    "title_bn": "আরবি বর্ণমালা ও মৌলিক উচ্চারণ",
    "title_ar": "الأبجدية العربية والنطق الأساسي",
    "title_en": "Arabic Alphabet & Basic Pronunciation",
    "objectives_bn": [
        "আরবি বর্ণমালার ২৮টি অক্ষর চিনতে পারা",
        "প্রতিটি অক্ষরের মৌলিক উচ্চারণ শেখা",
        "অক্ষরের আলাদা ও যুক্ত রূপ বোঝা",
        "কয়েকটি সাধারণ শব্দ পড়তে পারা",
    ],
    "dialect_focus": "both",
    "estimated_minutes": 25,
    "content": {
        "intro_bn": (
            "আসসালামু আলাইকুম! আজ থেকে আমরা আরবি শেখা শুরু করছি। "
            "কাতার ও উপসাগরীয় দেশে কথা বলার জন্য আরবি অক্ষর চিনা খুবই জরুরি। "
            "আজ আমরা বর্ণমালা ও উচ্চারণ শিখব।"
        ),
        "sections": [
            {
                "type": "alphabet",
                "title_bn": "আরবি বর্ণমালা (২৮টি অক্ষর)",
                "items": [
                    {"ar": "ا", "name_bn": "আলিফ", "sound": "া / আ", "note": "স্বরবর্ণের মতো"},
                    {"ar": "ب", "name_bn": "বা", "sound": "ব", "note": ""},
                    {"ar": "ت", "name_bn": "তা", "sound": "ত", "note": ""},
                    {"ar": "ث", "name_bn": "থা", "sound": "থ (ইংরেজি th)", "note": "কাতারিতে কখনো স-এর মতো"},
                    {"ar": "ج", "name_bn": "জীম", "sound": "জ / গ", "note": "উপসাগরে প্রায়ই 'য়' বা নরম জ"},
                    {"ar": "ح", "name_bn": "হা", "sound": "হ (গলা থেকে)", "note": "কঠিন হ"},
                    {"ar": "خ", "name_bn": "খা", "sound": "খ", "note": ""},
                    {"ar": "د", "name_bn": "দাল", "sound": "দ", "note": ""},
                    {"ar": "ذ", "name_bn": "যাল", "sound": "ধ / জ", "note": "কাতারিতে প্রায়ই 'দ'"},
                    {"ar": "ر", "name_bn": "রা", "sound": "র", "note": ""},
                    {"ar": "ز", "name_bn": "যাই", "sound": "জ", "note": ""},
                    {"ar": "س", "name_bn": "সীন", "sound": "স", "note": ""},
                    {"ar": "ش", "name_bn": "শীন", "sound": "শ", "note": ""},
                    {"ar": "ص", "name_bn": "সাদ", "sound": "স (ভারী)", "note": "মুখ গোল করে"},
                    {"ar": "ض", "name_bn": "দাদ", "sound": "দ (ভারী)", "note": "আরবির বিশেষ অক্ষর"},
                    {"ar": "ط", "name_bn": "তা", "sound": "ত (ভারী)", "note": ""},
                    {"ar": "ظ", "name_bn": "জা", "sound": "জ (ভারী)", "note": ""},
                    {"ar": "ع", "name_bn": "আইন", "sound": "আ (গলা থেকে)", "note": "গুরুত্বপূর্ণ"},
                    {"ar": "غ", "name_bn": "গাইন", "sound": "গ (গলা)", "note": ""},
                    {"ar": "ف", "name_bn": "ফা", "sound": "ফ", "note": ""},
                    {"ar": "ق", "name_bn": "কাফ", "sound": "ক / গ", "note": "কাতারিতে প্রায়ই 'গ'"},
                    {"ar": "ك", "name_bn": "কাফ", "sound": "ক", "note": ""},
                    {"ar": "ل", "name_bn": "লাম", "sound": "ল", "note": ""},
                    {"ar": "م", "name_bn": "মীম", "sound": "ম", "note": ""},
                    {"ar": "ن", "name_bn": "নূন", "sound": "ন", "note": ""},
                    {"ar": "ه", "name_bn": "হা", "sound": "হ", "note": "নরম হ"},
                    {"ar": "و", "name_bn": "ওয়াও", "sound": "ও / উ", "note": ""},
                    {"ar": "ي", "name_bn": "য়া", "sound": "ই / য়", "note": ""},
                ],
            },
            {
                "type": "harakat",
                "title_bn": "হারাকাত (স্বরচিহ্ন)",
                "items": [
                    {"symbol": "َ", "name_bn": "ফাতহা", "sound": "া (আ)", "example": "بَ = বা"},
                    {"symbol": "ِ", "name_bn": "কাসরা", "sound": "ি (ই)", "example": "بِ = বি"},
                    {"symbol": "ُ", "name_bn": "দাম্মা", "sound": "ু (উ)", "example": "بُ = বু"},
                    {"symbol": "ْ", "name_bn": "সুকুন", "sound": "স্বরহীন", "example": "بْ = ব্"},
                    {"symbol": "ّ", "name_bn": "শাদ্দা", "sound": "দ্বিগুণ", "example": "بّ = ব্ব"},
                ],
            },
            {
                "type": "vocabulary",
                "title_bn": "আজকের সাধারণ শব্দ",
                "words": [
                    {
                        "arabic": "مرحبا",
                        "arabic_harakat": "مَرْحَبًا",
                        "transliteration_bn": "মারহাবান",
                        "meaning_bn": "স্বাগতম / হ্যালো",
                        "meaning_en": "Hello / Welcome",
                        "category": "greeting",
                        "gulf_variant": "مرحبا / هلا",
                        "fusha_variant": "مَرْحَبًا",
                        "example_ar": "مرحبا! كيف حالك؟",
                        "example_bn": "মারহাবান! কেইফ হালুক?",
                    },
                    {
                        "arabic": "السلام عليكم",
                        "arabic_harakat": "السَّلَامُ عَلَيْكُمْ",
                        "transliteration_bn": "আসসালামু আলাইকুম",
                        "meaning_bn": "আপনার উপর শান্তি বর্ষিত হোক",
                        "meaning_en": "Peace be upon you",
                        "category": "greeting",
                        "gulf_variant": "السلام عليكم",
                        "fusha_variant": "السَّلَامُ عَلَيْكُمْ",
                        "example_ar": "السلام عليكم، صباح الخير",
                        "example_bn": "আসসালামু আলাইকুম, সাবাহ আল-খায়র",
                    },
                    {
                        "arabic": "شكرا",
                        "arabic_harakat": "شُكْرًا",
                        "transliteration_bn": "শুকরান",
                        "meaning_bn": "ধন্যবাদ",
                        "meaning_en": "Thank you",
                        "category": "courtesy",
                        "gulf_variant": "شكرا / مشكور",
                        "fusha_variant": "شُكْرًا",
                        "example_ar": "شكرا جزيلا",
                        "example_bn": "শুকরান জাযিলান",
                    },
                    {
                        "arabic": "نعم",
                        "arabic_harakat": "نَعَمْ",
                        "transliteration_bn": "নাআম",
                        "meaning_bn": "হ্যাঁ",
                        "meaning_en": "Yes",
                        "category": "basic",
                        "gulf_variant": "نعم / إي",
                        "fusha_variant": "نَعَمْ",
                    },
                    {
                        "arabic": "لا",
                        "arabic_harakat": "لَا",
                        "transliteration_bn": "লা",
                        "meaning_bn": "না",
                        "meaning_en": "No",
                        "category": "basic",
                        "gulf_variant": "لا",
                        "fusha_variant": "لَا",
                    },
                ],
            },
            {
                "type": "practice",
                "title_bn": "অনুশীলন",
                "exercises": [
                    {
                        "type": "match",
                        "prompt_bn": "অক্ষরের সাথে নাম মিলান",
                        "pairs": [
                            {"ar": "ب", "bn": "বা"},
                            {"ar": "م", "bn": "মীম"},
                            {"ar": "س", "bn": "সীন"},
                        ],
                    },
                    {
                        "type": "read",
                        "prompt_bn": "নিচের শব্দগুলো পড়ুন",
                        "items": ["بَاب", "سَلَام", "كِتَاب"],
                    },
                ],
            },
            {
                "type": "notes",
                "title_bn": "গুরুত্বপূর্ণ নোট",
                "text_bn": (
                    "১. আরবি ডান থেকে বামে লেখা হয়।\n"
                    "২. বেশিরভাগ অক্ষরের শুরু, মাঝে ও শেষে আলাদা রূপ থাকে।\n"
                    "৩. কাতারি উপভাষায় কিছু অক্ষরের উচ্চারণ ফুসহা থেকে আলাদা "
                    "(যেমন ق প্রায়ই 'গ' হয়)।\n"
                    "৪. আজকের শব্দগুলো মুখস্থ করুন — প্রতিদিন ব্যবহার হবে।"
                ),
            },
        ],
        "speaking_prompts": [
            {"ar": "السلام عليكم", "bn": "আসসালামু আলাইকুম বলুন"},
            {"ar": "مرحبا", "bn": "মারহাবান বলুন"},
            {"ar": "شكرا", "bn": "শুকরান বলুন"},
        ],
        "listening_notes_bn": "অডিও উপলব্ধ থাকলে প্রতিটি অক্ষর ও শব্দ শুনে অনুশীলন করুন।",
    },
}
