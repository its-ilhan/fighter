extends RefCounted
## The Bangla version of every text in the game. The rest of the code only knows English:
## Ui.text() and its friends ask here for the words to show.
##
## To change a translation, change the words on the right. A text that isn't here stays in
## English. PATTERNS are for texts with a name or a number in them: $1 is copied as it is,
## and @1 is translated too.

const Settings := preload("res://scripts/app/settings.gd")

const WORDS := {
	# The main menu
	"FIGHTER": "ফাইটার", "ONE ON ONE": "একের বিরুদ্ধে এক", "CHOOSE A LEVEL": "লেভেল বেছে নাও",
	"2 PLAYERS": "২ জন খেলোয়াড়", "VS COMPUTER": "কম্পিউটারের সাথে", "TRAINING": "প্র্যাকটিস",
	"AVATARS": "অ্যাভাটার", "MOVES": "মুভ", "SETTINGS": "সেটিংস", "QUIT": "বের হও",
	"EASY": "সহজ", "MEDIUM": "মাঝারি", "HARD": "কঠিন", "BACK": "ফিরে যাও", "MENU": "মেনু", "MAIN MENU": "মূল মেনু",
	"UP / DOWN: MOVE    ENTER: CHOOSE    ESC: BACK": "উপর / নিচ: সরাও    ENTER: বেছে নাও    ESC: ফিরে যাও",
	"ARROWS: MOVE    ENTER: CHOOSE    ESC: BACK": "অ্যারো: সরাও    ENTER: বেছে নাও    ESC: ফিরে যাও",
	"ARROWS OR MOUSE: MOVE    ENTER: OK    ESC: BACK": "অ্যারো বা মাউস: সরাও    ENTER: ঠিক আছে    ESC: ফিরে যাও",
	"LEFT / RIGHT: CHANGE    ESC: BACK": "বাম / ডান: বদলাও    ESC: ফিরে যাও",
	"UP / DOWN OR MOUSE: LOOK    ESC: BACK": "উপর / নিচ বা মাউস: দেখো    ESC: ফিরে যাও",
	"TYPE A NAME    ENTER: SAVE    ESC: CANCEL": "নাম লেখো    ENTER: সেভ    ESC: বাতিল",
	# Online
	"ONLINE": "অনলাইন", "OPPONENT": "প্রতিপক্ষ", "COMES OVER THE INTERNET": "আসবে ইন্টারনেট দিয়ে",
	"PLAY A FRIEND": "বন্ধুর সাথে খেলো", "GET A CODE FOR YOUR FRIEND": "বন্ধুর জন্য একটা কোড নাও",
	"TYPE A CODE": "কোড লেখো", "YOUR FRIEND HAS ONE": "কোডটা বন্ধুর কাছে আছে", "QUICK MATCH": "ঝটপট ম্যাচ",
	"FIGHT ANYBODY WHO IS ONLINE": "অনলাইনে যে আছে তার সাথেই লড়ো", "SAME WI-FI ONLY, FOR NOW": "আপাতত শুধু একই WI-FI-তে", "NOT SET UP YET": "এখনো চালু হয়নি",
	"GIVE THIS CODE TO YOUR FRIEND": "কোডটা বন্ধুকে দাও", "WAITING FOR YOUR FRIEND": "বন্ধুর জন্য অপেক্ষা", "COPY THE CODE": "কোড কপি করো", "COPIED!": "কপি হয়েছে!",
	"SAME WI-FI BUT NOTHING HAPPENS?": "একই WI-FI, তবু কিছু হচ্ছে না?", "TYPE YOUR FRIEND'S CODE": "বন্ধুর কোডটা লেখো",
	"LOOKING FOR SOMEBODY": "কাউকে খোঁজা হচ্ছে", "NOBODY YET. LEAVE THIS OPEN,": "এখনো কেউ নেই। এভাবেই রাখো,", "OR PLAY A FRIEND WITH A CODE.": "নাহলে কোড দিয়ে বন্ধুর সাথে খেলো।",
	"HERE COMES": "আসছে", "LEAVE": "বের হও", "STOP": "থামাও", "THE OTHER PLAYER": "অন্য খেলোয়াড়",
	"ONLY YOUR AVATAR AND ITS NAME ARE SENT, NEVER YOUR PHOTO": "শুধু তোমার অ্যাভাটার আর নাম পাঠানো হয়, ছবি কখনো না",
	"BOTH OF YOU CHOOSE. ONE OF THE TWO IS PICKED.": "দুজনেই বেছে নাও। দুটোর একটা হবে।", "YOU FIGHT HERE:": "লড়াই হবে এখানে:",
	"YOU WIN!": "তুমি জিতেছ!", "THE FIGHT GOES ON!": "লড়াই কিন্তু চলছে!", "LEAVE THE FIGHT": "লড়াই ছেড়ে যাও", "ESC: ALL MOVES AND SETTINGS": "ESC: সব মুভ আর সেটিংস",
	"FIND SOMEBODY ELSE": "অন্য কাউকে খোঁজো", "NO FIGHT WITH THIS CODE": "এই কোডে কেউ নেই", "NO CONNECTION TO THE INTERNET": "ইন্টারনেট নেই",
	"NOT THE SAME VERSION OF THE GAME": "দুজনের গেমের ভার্সন এক না", "THE TWO GAMES WERE NOT THE SAME": "দুই গেম মিলছিল না",
	"PICTURE": "ছবি", "SHARP": "ঝকঝকে", "FOR SLOW LAPTOPS": "ধীর ল্যাপটপের জন্য", "TOO SLOW? SETTINGS > PICTURE": "গেম ধীর? সেটিংস > ছবি",
	"THE FOLDER avatar_maker IS MISSING.": "avatar_maker ফোল্ডারটা নেই।", "UNZIP THE WHOLE GAME AGAIN.": "পুরো গেমটা আবার আনজিপ করো।",
	# Who fights
	"WHO FIGHTS?": "কে লড়বে?", "YOU": "তুমি", "COMPUTER": "কম্পিউটার", "PARTNER": "সঙ্গী",
	"TAKE MY PHOTO": "আমার ছবি তোলো", "TAKE A PHOTO": "ছবি তোলো", "BECOME A FIGHTER": "নিজেই ফাইটার হও",
	"FIGHT AGAINST A FRIEND": "বন্ধুর সাথে লড়ো", "SAVED AVATARS": "সেভ করা অ্যাভাটার", "NONE YET": "এখনো নেই",
	"NO AVATAR": "অ্যাভাটার ছাড়া", "THE PLAIN FIGHTER": "সাধারণ ফাইটার", "SAME AS LAST TIME": "আগের বারের মতো",
	"READY": "তৈরি", "READY!": "তৈরি!", "CHANGE": "বদলাও", "COLOUR": "রং", "COLOUR ": "রং",
	"CHOOSE YOUR OWN FIGHTER FIRST": "আগে নিজের ফাইটার বেছে নাও", "CLICK OR PRESS OK TO CHOOSE": "ক্লিক করে বেছে নাও",
	"RED": "লাল", "BLUE": "নীল", "GREEN": "সবুজ", "YELLOW": "হলুদ", "PURPLE": "বেগুনি", "ORANGE": "কমলা", "PINK": "গোলাপি",
	"TEAL": "ফিরোজা", "BLACK": "কালো", "WHITE": "সাদা", "GREY": "ধূসর",
	# Where
	"CHOOSE A LOCATION": "কোথায় লড়বে?", "RANDOM": "যেকোনোটা", "A SURPRISE": "চমক থাকুক",
	"OLD DHAKA ROOFTOP": "পুরান ঢাকার ছাদ", "SUNSET. KITES. NO SHOES PLEASE.": "সূর্যাস্ত, ঘুড়ি, আর জুতা খুলে আসা",
	"BURIGANGA LAUNCH": "বুড়িগঙ্গার লঞ্চ", "MIDNIGHT ON THE RIVER.": "মাঝরাতে নদীর বুকে",
	"BUSY STREET": "ব্যস্ত রাস্তা", "TEA, TRAFFIC AND A CROWD.": "চা, জ্যাম আর মানুষের ভিড়",
	"FIGHT HERE": "এখানেই লড়ব",
	"LEFT / RIGHT OR CLICK: LOOK    OK: FIGHT HERE    ESC: BACK": "বাম / ডান বা ক্লিক: দেখো    OK: এখানেই লড়ব    ESC: ফিরে যাও",
	# The fight
	"VS": "বনাম", "GET READY": "তৈরি হও", "FIGHT!": "লড়ো!", "K.O.": "কুপোকাত!", "TIME UP": "সময় শেষ", "DRAW": "ড্র",
	"FINISH IT!": "শেষ করে দাও!", "KITE EXPRESS": "ঘুড়ি এক্সপ্রেস", "OVERBOARD!": "সোজা পানিতে!", "FREE RIDE": "ফ্রি রিকশা",
	"BIRYANI TIME": "বিরিয়ানি টাইম", "SIX!": "ছক্কা!", "THROW ESCAPED": "ছাড়া পেয়েছে",
	"REPLAY    ESC: LEAVE": "রিপ্লে    ESC: বের হও", "PAUSED   SPACE: NEXT FRAME   ESC: PLAY": "থেমে আছে   SPACE: পরের ফ্রেম   ESC: চালাও",
	"DOWN + ATTACK: LOW MOVES": "নিচ + আক্রমণ: নিচু মুভ", "LIGHT + HEAVY: THROW": "হালকা + ভারী: আছাড়",
	"TAP FORWARD TWICE: RUN": "সামনে দুইবার চাপো: দৌড়", "ARROW KEYS": "অ্যারো কী",
	"ESC: PAUSE, ALL MOVES AND SETTINGS": "ESC: থামাও, সব মুভ আর সেটিংস",
	# Paused
	"PAUSED": "থেমে আছে", "KEEP PLAYING": "খেলা চালাও", "RESTART MATCH": "ম্যাচ আবার শুরু", "SHOW MOVES": "মুভ দেখাও",
	"HITBOXES": "হিটবক্স", "SHOWN": "দেখা যাচ্ছে", "HIDDEN": "লুকানো", "ALL MOVES": "সব মুভ", "CHANGE FIGHTERS": "ফাইটার বদলাও",
	"ON": "চালু", "OFF": "বন্ধ", "STANDS": "দাঁড়িয়ে থাকে", "CROUCHES": "বসে থাকে", "BLOCKS STANDING": "দাঁড়িয়ে ব্লক",
	"BLOCKS CROUCHING": "বসে ব্লক", "JUMPS": "লাফায়", "FIGHTS: EASY": "লড়ে: সহজ", "FIGHTS: MEDIUM": "লড়ে: মাঝারি",
	"FIGHTS: HARD": "লড়ে: কঠিন", "PLAYER 2'S KEYS": "খেলোয়াড় ২-এর কী",
	# After the match
	"ROUNDS": "রাউন্ড", "HITS": "হিট", "BLOCKED": "ব্লক", "BEST COMBO": "সেরা কম্বো", "DAMAGE": "ড্যামেজ",
	"REMATCH": "আবার লড়ো", "CHANGE LOCATION": "জায়গা বদলাও", "WATCH REPLAY": "রিপ্লে দেখো", "SAVE KO VIDEO": "KO ভিডিও সেভ করো",
	"MAKING YOUR VIDEO": "ভিডিও তৈরি হচ্ছে", "VIDEO SAVED": "ভিডিও সেভ হয়েছে", "OPEN THE FOLDER": "ফোল্ডার খোলো",
	"IT IS IN YOUR VIDEOS FOLDER": "তোমার Videos ফোল্ডারে আছে", "ESC: STOP": "ESC: থামাও", "PUTTING IT TOGETHER": "জোড়া লাগানো হচ্ছে",
	"THE VIDEO COULD NOT BE MADE": "ভিডিও বানানো গেল না", "THIS NEEDS ONE MORE DOWNLOAD.": "আরেকটা জিনিস ডাউনলোড করতে হবে।",
	"OPEN THE PROJECT FOLDER": "প্রজেক্ট ফোল্ডার খুলে", "AND DOUBLE-CLICK": "ডাবল ক্লিক করো",
	# Settings
	"VOLUME": "ভলিউম", "SOUND EFFECTS": "সাউন্ড ইফেক্ট", "MUSIC": "মিউজিক", "LANGUAGE": "ভাষা", "ENGLISH": "ENGLISH", "BANGLA": "বাংলা",
	"SCREEN SHAKE AND FLASHES": "স্ক্রিন কাঁপা ও ঝলক", "FULL SCREEN": "ফুল স্ক্রিন", "WINDOW SIZE": "উইন্ডোর মাপ", "FIT SCREEN": "স্ক্রিনের মাপে",
	"SMOOTH SCREEN (V-SYNC)": "মসৃণ স্ক্রিন (V-SYNC)", "CHANGE CONTROLS": "কন্ট্রোল বদলাও",
	"SCREEN OPTIONS WORK WHEN THE GAME HAS ITS OWN WINDOW": "গেম নিজের উইন্ডোতে চললে স্ক্রিনের অপশন কাজ করে",
	# Controls
	"CONTROLS": "কন্ট্রোল", "P1 KEYS": "খে ১ কী", "P2 KEYS": "খে ২ কী", "P1 PAD": "খে ১ প্যাড", "P2 PAD": "খে ২ প্যাড",
	"UP / JUMP": "উপর / লাফ", "DOWN / CROUCH": "নিচ / বসা", "LEFT": "বাম", "RIGHT": "ডান", "UP": "উপর", "DOWN": "নিচ", "ARROWS": "অ্যারো", "LIGHT PUNCH": "হালকা ঘুষি",
	"HEAVY PUNCH": "ভারী ঘুষি", "KICK": "কিক", "BLOCK": "ব্লক", "TAUNT": "খ্যাপানো",
	"RESET ALL CONTROLS": "সব কন্ট্রোল আগের মতো", "CONTROLS RESET": "কন্ট্রোল আগের মতো হয়েছে", "SAVED": "সেভ হয়েছে",
	"THAT KEY IS USED BY THE MENUS": "এই কী মেনুতে লাগে", "ENTER: CHANGE    ESC: BACK": "ENTER: বদলাও    ESC: ফিরে যাও",
	"THE LEFT STICK ALWAYS MOVES.  THROW = LIGHT + HEAVY TOGETHER": "বাম স্টিকে সবসময় নড়া যায়।  আছাড় = হালকা + ভারী একসাথে",
	# Moves
	"CROUCH PUNCH": "বসে ঘুষি", "UPPERCUT": "আপারকাট", "SWEEP": "ল্যাং", "JUMP KICK": "উড়ন্ত কিক", "CHARGE": "ধাক্কা",
	"GROUND SLAM": "মাটি কাঁপানো", "ENERGY BALL": "শক্তির গোলা", "THROW": "আছাড়",
	"LIGHT": "হালকা", "HEAVY": "ভারী", "DOWN + LIGHT": "নিচ + হালকা", "DOWN + HEAVY": "নিচ + ভারী", "DOWN + KICK": "নিচ + কিক",
	"ANY ATTACK IN THE AIR": "শূন্যে যেকোনো আক্রমণ", "DOWN, FORWARD, HEAVY": "নিচ, সামনে, ভারী",
	"DOWN, FORWARD, LIGHT": "নিচ, সামনে, হালকা", "DOWN, BACK, LIGHT OR HEAVY": "নিচ, পেছনে, হালকা বা ভারী",
	"FORWARD = TOWARDS THE OTHER FIGHTER, BACK = AWAY": "সামনে = প্রতিপক্ষের দিকে, পেছনে = উল্টো দিকে",
	"DOWN, FORWARD, LIGHT: ENERGY BALL": "নিচ, সামনে, হালকা: শক্তির গোলা",
	"LIGHT + HEAVY TOGETHER": "হালকা + ভারী একসাথে",
	"QUICK. COMBOS INTO ALMOST ANYTHING": "দ্রুত। এর পরে প্রায় সব মুভ জোড়া যায়", "SLOWER, HURTS MORE": "ধীর, কিন্তু বেশি লাগে",
	"GOOD REACH": "দূর পর্যন্ত যায়", "QUICK, FROM A CROUCH": "দ্রুত, বসা অবস্থা থেকে", "HITS JUMPING OPPONENTS": "লাফানো প্রতিপক্ষকে লাগে",
	"MUST BE BLOCKED CROUCHING": "বসে ব্লক করতে হয়", "MUST BE BLOCKED STANDING": "দাঁড়িয়ে ব্লক করতে হয়",
	"RUSHES FORWARD AND KNOCKS DOWN": "ছুটে গিয়ে ফেলে দেয়", "SLOW. MUST BE BLOCKED CROUCHING": "ধীর। বসে ব্লক করতে হয়",
	"HITS FROM FAR AWAY. ONE AT A TIME": "দূর থেকে লাগে। একবারে একটা", "BEATS BLOCKING. PRESS IT TOO TO ESCAPE": "ব্লকেও কাজ করে। বাঁচতে তুমিও চাপো",
	"JUST FOR SHOW": "শুধুই ভাব নেওয়া", "COMBO: LIGHT, THEN HEAVY, THEN CHARGE    RUN: TAP FORWARD TWICE": "কম্বো: হালকা, তারপর ভারী, তারপর ধাক্কা    দৌড়: সামনে দুইবার",
	# The gallery
	"NEW AVATAR": "নতুন অ্যাভাটার", "MADE FROM ONE PHOTO": "একটা ছবি থেকেই তৈরি", "RENAME": "নাম বদলাও", "DELETE": "মুছে ফেলো",
	"DELETE FOR GOOD": "একেবারে মুছে ফেলো", "OLD STYLE. MAKE A NEW ONE WITH +": "পুরোনো ধরন। + দিয়ে নতুন বানাও",
	# Taking a photo
	"MALE OR FEMALE?": "ছেলে না মেয়ে?", "MALE": "ছেলে", "FEMALE": "মেয়ে", "THE PERSON IN THE PHOTO": "ছবিতে যে থাকবে",
	"ONE PHOTO, WHOLE BODY, FACING YOU.": "একটা ছবি, পুরো শরীর, সামনে থেকে।", "YOU GET THE CLOTHES YOU WEAR NOW.": "এখন যে কাপড় পরে আছো, সেটাই থাকবে।",
	"THE PHOTO ITSELF IS NEVER KEPT.": "ছবিটা কখনো জমা রাখা হয় না।", "LAPTOP CAMERA": "ল্যাপটপের ক্যামেরা", "PHONE": "ফোন", "PHOTO FROM THIS PC": "এই কম্পিউটারের ছবি",
	"TRY AGAIN": "আবার চেষ্টা করো", "ANOTHER WAY": "অন্যভাবে", "STARTING": "শুরু হচ্ছে", "THE FIRST TIME CAN TAKE": "প্রথমবার একটু", "A LITTLE LONGER": "বেশি সময় লাগতে পারে",
	"THE AVATAR MAKER IS NOT": "অ্যাভাটার মেকার এখনো", "INSTALLED YET. OPEN THE PROJECT": "ইনস্টল হয়নি। প্রজেক্ট ফোল্ডার", "FOLDER AND DOUBLE-CLICK": "খুলে ডাবল ক্লিক করো",
	"IT DOWNLOADS ABOUT 290 MB, ONCE.": "একবারই প্রায় ২৯০ MB ডাউনলোড হবে।",
	"ALLOW PHONES": "ফোনকে ঢুকতে দাও", "WINDOWS KEEPS PHONES OUT UNTIL YOU": "তুমি অনুমতি না দিলে WINDOWS", "ALLOW THEM. THIS IS NEEDED ONCE.": "ফোনকে ঢুকতে দেয় না। একবারই লাগবে।",
	"PRESS THE BUTTON, THEN CLICK YES": "বোতাম চাপো, WINDOWS জিজ্ঞেস", "WHEN WINDOWS ASKS.": "করলে YES দাও।", "TRY WITHOUT IT": "এটা ছাড়াই চেষ্টা করো",
	"SCAN ME WITH A PHONE": "ফোন দিয়ে স্ক্যান করো", "CARRY ON WITH THE PHONE": "এবার ফোনে করো", "THE PHONE SAYS WHAT TO FIX": "কী ঠিক করতে হবে ফোনে লেখা আছে",
	"SAME WI-FI AS THIS LAPTOP": "ল্যাপটপ আর ফোন একই WI-FI-তে", "PAGE DOESN'T OPEN?": "পেজ খুলছে না?",
	"1. IS THE PHONE ON THE SAME WI-FI": "১. ফোন কি ল্যাপটপের একই WI-FI-তে,", "AS THIS LAPTOP, NOT MOBILE DATA?": "নাকি মোবাইল ডাটায়?",
	"2. ALLOW PHONES IN WINDOWS BELOW.": "২. নিচে ফোনকে ঢুকতে দাও।", "3. SOME WI-FI KEEPS DEVICES APART.": "৩. কিছু WI-FI ডিভাইস আলাদা রাখে।",
	"TURN ON MOBILE HOTSPOT IN WINDOWS": "WINDOWS-এর MOBILE HOTSPOT", "AND PUT THE PHONE ON THAT.": "চালু করে ফোন তাতে জোড়ো।",
	"ALLOW PHONES IN WINDOWS": "WINDOWS-এ ফোনকে ঢুকতে দাও", "TRY ANOTHER CODE": "অন্য কোড দেখাও", "USE THE LAPTOP CAMERA": "ল্যাপটপের ক্যামেরা নাও", "BACK TO THE CODE": "কোডে ফিরে যাও",
	"CHOOSE A PHOTO IN THE": "যে উইন্ডো খুলেছে", "WINDOW THAT OPENED": "সেখান থেকে ছবি বেছে নাও",
	"OPENING CAMERA": "ক্যামেরা খুলছে", "STAND ANYWHERE, HEAD TO SHOES": "যেকোনো জায়গায় দাঁড়াও, মাথা থেকে জুতা পর্যন্ত",
	"I DON'T SEE YOU YET": "তোমাকে এখনো দেখছি না", "STEP BACK: SHOW YOUR WHOLE HEAD": "পেছাও: পুরো মাথা দেখাও", "STEP BACK: SHOW YOUR SHOES": "পেছাও: জুতা দেখাও",
	"MOVE A BIT TO YOUR LEFT": "একটু তোমার বামে সরো", "MOVE A BIT TO YOUR RIGHT": "একটু তোমার ডানে সরো", "TURN TO THE CAMERA": "ক্যামেরার দিকে ঘোরো",
	"COME A BIT CLOSER": "একটু কাছে এসো", "PERFECT. STAY THERE!": "একদম ঠিক। ওখানেই থাকো!",
	"DRAWING YOU": "তোমাকে আঁকছি", "DRAWING": "আঁকছি", "MAKING YOUR FIGHTER": "তোমার ফাইটার তৈরি হচ্ছে", "IS THIS YOU?": "এটা কি তুমি?",
	"SAVE AND PLAY": "সেভ করে খেলো", "PLAY, DON'T SAVE": "সেভ না করে খেলো", "SAVE": "সেভ করো", "NAME": "নাম", "I AM": "আমি", "HAIR": "চুল", "GLASSES": "চশমা",
	"BEARD": "দাড়ি", "SKIN TONE": "গায়ের রং", "SHIRT": "জামা", "LEGS": "নিচে", "NEW PHOTO": "নতুন ছবি", "TYPE A NAME, THEN PRESS ENTER": "নাম লিখে ENTER চাপো",
	"SHORT": "ছোট", "LONG": "লম্বা", "SCARF": "স্কার্ফ", "NONE": "নেই", "SHOULDER": "কাঁধ পর্যন্ত", "PONYTAIL": "পনিটেইল", "BUN": "খোঁপা", "TIED": "বাঁধা", "HAT": "টুপি", "CAP": "ক্যাপ", "SHADES": "সানগ্লাস",
	"STUBBLE": "খোঁচা দাড়ি", "PHOTO": "ছবির মতো", "TROUSERS": "প্যান্ট", "SHORTS": "হাফ প্যান্ট", "SKIRT": "স্কার্ট", "LONG SKIRT": "লম্বা স্কার্ট", "ARMS": "হাত", "SHOES": "জুতা", "FEET": "পা", "SANDALS": "স্যান্ডেল", "BAREFOOT": "খালি পা",
	# When something goes wrong
	"THE PHOTO HELPER DID NOT ANSWER.": "ফটো হেল্পার সাড়া দিচ্ছে না।", "THE PHOTO HELPER STOPPED.": "ফটো হেল্পার থেমে গেছে।",
	"THE PHOTO HELPER DID NOT START. RUN setup_avatars.bat AGAIN.": "ফটো হেল্পার চালু হয়নি। setup_avatars.bat আবার চালাও।",
	"THE WINDOW TO CHOOSE A PHOTO DID NOT OPEN.": "ছবি বাছার উইন্ডো খোলেনি।", "THE AVATAR COULD NOT BE SAVED.": "অ্যাভাটার সেভ করা গেল না।",
	"THAT DID NOT WORK. TRY AGAIN WITH A NEW PHOTO.": "কাজ হলো না। নতুন ছবি দিয়ে আবার চেষ্টা করো।", "THAT DIDN'T WORK.": "কাজ হলো না।",
	"NO CAMERA FOUND, OR ANOTHER APP IS USING IT.": "ক্যামেরা পাওয়া যায়নি, বা অন্য অ্যাপ ব্যবহার করছে।", "THE CAMERA STOPPED.": "ক্যামেরা থেমে গেছে।",
	"I CAN'T TELL YOU APART FROM THE BACKGROUND. STAND IN FRONT OF A PLAINER WALL.": "পেছনের সাথে মিশে যাচ্ছো। সাদামাটা দেয়ালের সামনে দাঁড়াও।",
	"I CAN'T SEE YOUR FACE. LOOK AT THE CAMERA, WITH NOTHING IN FRONT OF YOUR FACE.": "মুখ দেখা যাচ্ছে না। মুখের সামনে কিছু না রেখে ক্যামেরার দিকে তাকাও।",
	"TURN TO THE CAMERA AND TAKE IT AGAIN.": "ক্যামেরার দিকে ঘুরে আবার তোলো।", "YOU ARE TOO FAR AWAY. COME A LITTLE CLOSER.": "অনেক দূরে আছো। একটু কাছে এসো।",
	"I CAN'T OPEN THIS PHOTO. TAKE A NEW ONE.": "ছবিটা খোলা যাচ্ছে না। নতুন একটা তোলো।", "I CAN'T OPEN THIS FILE.": "ফাইলটা খোলা যাচ্ছে না।",
	"I CAN'T SEE A PERSON. STEP BACK UNTIL YOUR WHOLE BODY FITS, AND TURN ON A LIGHT.": "কাউকে দেখা যাচ্ছে না। পুরো শরীর দেখা যাওয়া পর্যন্ত পেছাও, আর আলো জ্বালাও।",
	"YOUR HEAD IS CUT OFF. LEAVE SOME SPACE ABOVE IT.": "মাথা কেটে গেছে। মাথার উপরে একটু জায়গা রাখো।",
	"CONTROLLER UNPLUGGED": "কন্ট্রোলার খুলে গেছে", "CONTROLLER CONNECTED": "কন্ট্রোলার লেগেছে",
	"KEY": "কী", "GAMEPAD BUTTON": "প্যাডের বোতাম",
}

const PATTERNS := [
	["^< (.+) >$", "< @1 >"],
	["^< (.+)$", "< @1"],
	["^ROUND (\\d+)$", "রাউন্ড $1"],
	["^WAITING FOR (.+)$", "@1-এর জন্য অপেক্ষা"],
	["^(.+) IS CHOOSING\\.\\.\\.$", "@1 বেছে নিচ্ছে..."],
	["^(.+) HAS CHOSEN$", "@1 বেছে নিয়েছে"],
	["^(.+) WANTS A REMATCH!$", "@1 আবার লড়তে চায়!"],
	["^THE CONNECTION TO (.+) WAS LOST$", "@1-এর সাথে সংযোগ কেটে গেছে"],
	["^(.+) LEFT$", "@1 চলে গেছে"],
	["^LOOKING FOR ([A-Z]{4})$", "$1 খোঁজা হচ্ছে"],
	["^CONTROLLER: UP / DOWN  (.)$", "কন্ট্রোলার: উপর / নিচ  $1"],
	["^(.+) WINS THE ROUND$", "রাউন্ড জিতল @1"],
	["^(.+) WINS!$", "@1 জিতেছে!"],
	["^(\\d+) HITS$", "$1 হিট"],
	["^PLAYER (\\d)( 2)?$", "খেলোয়াড় $1$2"],
	["^PLAYER (\\d): (.+)$", "খেলোয়াড় $1: $2"],
	["^CPU (.+)$", "কম্পিউটার @1"],
	["^LEVEL: (.+)$", "লেভেল: @1"],
	["^KEEP (.+)$", "@1 থাকুক"],
	["^(\\d+) TO CHOOSE FROM$", "$1টা আছে"],
	["^(.+): MOVE  (.+): OK  (.+): BACK$", "@1: সরাও  $2: ঠিক আছে  $3: ফেরা"],
	["^MOVE   (.+)$", "নড়াচড়া   @1"],
	["^LIGHT (.+)   HEAVY (.+)   TAUNT (.+)$", "হালকা $1   ভারী $2   খ্যাপানো $3"],
	["^KICK  (.+)   BLOCK (.+)$", "কিক $1   ব্লক $2"],
	["^PRESS A (.+) FOR (.+)    ESC: CANCEL$", "@2: একটা @1 চাপো    ESC: বাতিল"],
	["^DAMAGE (\\d+)$", "ড্যামেজ $1"],
	["^STANCE (\\d+) OF 72$", "৭২টা ভঙ্গির $1টা"],
	["^CLICK OR PRESS OK: (\\d+) SECOND TIMER$", "ক্লিক করো: $1 সেকেন্ড পরে ছবি"],
	["^NOT IN THE PHOTO: ([A-Z]+)$", "ছবিতে নেই: @1"],
	["^NOT IN THE PHOTO: ([A-Z]+), ([A-Z]+)$", "ছবিতে নেই: @1, @2"],
	["^NOT IN THE PHOTO: ([A-Z]+), ([A-Z]+), ([A-Z]+)$", "ছবিতে নেই: @1, @2, @3"],
	["^CONTROLLER CONNECTED: (.+)$", "কন্ট্রোলার লেগেছে: @1"],
	["^([A-Z ,']+[A-Z'])(\\.{1,3})$", "@1$2"],
]

static var _expressions: Array[RegEx] = []
static var _known := {}
## Texts without a translation, for the tests.
static var missing := {}


static func t(words: String) -> String:
	if not Settings.bangla or words == "":
		return words
	if not _known.has(words):
		if _known.size() > 2000:
			_known.clear()
		_known[words] = _translate(words)
	return _known[words]


static func _translate(words: String) -> String:
	if WORDS.has(words):
		return WORDS[words]
	if _expressions.is_empty():
		for pattern: Array in PATTERNS:
			_expressions.append(RegEx.create_from_string(pattern[0]))
	for i in PATTERNS.size():
		var found := _expressions[i].search(words)
		if found == null:
			continue
		var out: String = PATTERNS[i][1]
		for n in range(1, found.get_group_count() + 1):
			var part := found.get_string(n)
			out = out.replace("$%d" % n, digits(part) if part.strip_edges().is_valid_int() else part).replace("@%d" % n, _translate(part))
		return out
	if RegEx.create_from_string("^[0-9 .:%/+-]+$").search(words) != null:
		return digits(words)
	if RegEx.create_from_string("[A-Z]{3}").search(words) != null:
		missing[words] = true
	return words


static func digits(words: String) -> String:
	for i in 10:
		words = words.replace(str(i), String.chr(0x09e6 + i))
	return words
