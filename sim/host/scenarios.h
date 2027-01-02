// What happens in each scenario, and what the serial log and display must and must not say.
// Someone stands in front 5 s after power-up unless the scenario says otherwise.
#pragma once
void arrives(double s) { in(s, [] { userCm = 40; }); }
void leaves() { userCm = 200; }
void secretKey() {                 // the vectors' key, as machine 1, so the codes are known
  nvs["machine"] = 1;
  nvsKey = "";
  for (int i = 0; i < 32; i++) nvsKey += (char)i;
}
typedef std::map<std::string, Action> Scenarios;

#ifdef TEST_SKETCH                 // ecopulse_test.ino
void bench() { endAt = 12000000; attr["startLeft"] = 10; userCm = 50; }
const Scenarios scenarios = {
  {"test shutter", [] { bench(); type(1, "1\r\n"); type(3, "1\n");
    want("Shutter, direction pin HIGH", "done after 100 steps"); never("STOPPED"); }},
  {"test cradle", [] { bench(); type(1, "4\n"); want("reached a switch", "cradle centre:ON"); never("STOPPED"); }},
  {"test cradle end", [] { bench(); attr["startLeft"] = 68; type(1, "3\n"); want("STOPPED: end switch", "AT END"); }},
  {"test leave end", [] { bench(); attr["startLeft"] = 75; type(1, "4\n");
    want("already at an end", "done after 133 steps"); }},
  {"test door open", [] { bench(); doorOpen = true; type(1, "1\n");
    want("A door is open: no movement"); never("direction pin"); }},
  {"test door opens", [] { bench(); type(1, "1\n"); in(1.2, [] { doorOpen = true; }); want("STOPPED: door opened"); }},
  {"test stop key", [] { bench(); type(1, "1\n"); type(1.2, "x\n"); want("STOPPED by you"); }},
  {"test inputs", [] { bench(); plasticCm = -1; type(1, "w\n"); in(2, [] { metal = true; }); type(3, "x");
    type(4, "u\n"); type(6, "x"); type(7, "c\n"); type(10, "d\n");
    want("METAL", "plastic NO ECHO", "user 50 cm", "NO ANSWER", "I2C device at 0x27"); }},
};
#else                              // ecopulse_main.ino
const Scenarios scenarios = {
  // ----- One visit -----
  {"plastic", [] { arrives(5); oneItem(); on("EVENT", leaves);
    want("Tipped LEFT", "{\"item\":\"plastic\"}", "CODE 56782 08737 machine=0 counter=1 plastic=1 metal=0 TEST"); never("FAULT"); }},
  {"metal", [] { arrives(5); oneItem(); attr["sees"] = 2; metal = true; on("EVENT", leaves);
    want("Tipped RIGHT", "{\"item\":\"metal\"}", "CODE 99702 60516"); never("FAULT"); }},
  {"metal sensor misses", [] { arrives(5); oneItem(); attr["sees"] = 2; want("Tipped RIGHT", "EVENT"); never("FAULT"); }},
  {"camera and sensor disagree", [] { arrives(5); oneItem(); metal = true; takesItBack();
    want("giving it back", "RETURN_ITEM -> IDLE"); never("FAULT", "Tipped", "CODE"); }},
  {"low confidence", [] { arrives(5); oneItem(); attr["confidence"] = 50; takesItBack();
    want("RETURN_ITEM -> IDLE"); never("FAULT", "Tipped", "CODE"); }},
  {"camera silent", [] { arrives(5); oneItem(); attr["sees"] = 3; takesItBack();
    want("Camera: no answer", "RETURN_ITEM -> IDLE"); never("FAULT", "Tipped", "CODE"); }},
  {"no item", [] { arrives(5); want("No item: closing", "WAIT_ITEM -> IDLE"); never("FAULT", "Session"); }},
  {"one bin full", [] { arrives(5); oneItem(); plasticCm = 5; takesItBack();
    want("bin is full", "RETURN_ITEM -> IDLE"); never("Tipped", "FAULT"); }},
  {"both bins full", [] { arrives(5); plasticCm = 5; metalCm = -1; want("FULL"); never("-> OPEN"); }},
  {"no display", [] { arrives(5); displayFitted = false; oneItem(); on("EVENT", leaves);
    want("No display found", "Tipped LEFT", "EVENT"); never("FAULT"); }},
  {"counters", [] { arrives(5); nvs["plastic"] = 7; oneItem(); on("EVENT", [] { leaves(); type(.1, "s"); type(4, "z"); });
    want("plastic=8 metal=0", "Counters cleared"); never("FAULT"); }},
  // ----- Faults and doors -----
  {"port blocked once", [] { arrives(5); oneItem(); on("OPEN -> WAIT", [] { attr["fault"] = 1; });
    on("try 1/3", [] { attr["fault"] = 0; }); want("try 1/3", "EVENT"); never("FAULT"); }},
  {"port stays blocked", [] { arrives(5); oneItem(); on("OPEN -> WAIT", [] { attr["fault"] = 1; });
    want("try 3/3", "FAULT: Shutter blocked"); never("Tipped"); }},
  {"end wire cut at start", [] { arrives(5); attr["fault"] = 2; want("FAULT: End switch wire"); never("-> OPEN"); }},
  {"end wire cut later", [] { arrives(5); oneItem(); on("Decision", [] { attr["fault"] = 2; });
    want("FAULT: End switch wire"); never("EVENT"); }},
  {"belt slips", [] { arrives(5); oneItem(); on("Decision", [] { attr["fault"] = 3; });
    want("FAULT: Cradle stuck"); never("EVENT"); }},
  {"emergency stop", [] { arrives(5); oneItem(); on("-> CLOSE", [] { motorPower(false); }); want("FAULT"); never("EVENT"); }},
  {"emergency stop, then reset", [] { arrives(5); oneItem(); on("Decision", [] { in(.4, [] { motorPower(false); }); });
    on("FAULT", [] { in(2, [] { motorPower(true); itemCm = 35; leaves(); }); type(2, "r"); });
    want("FAULT: Cradle stuck", "FAULT -> BOOT", "BOOT -> IDLE"); never("EVENT"); }},
  {"door opens while tipping", [] { arrives(5); oneItem();
    on("Decision", [] { in(.4, [] { doorOpen = true; }); in(5, [] { doorOpen = false; }); in(12, [] { itemCm = 35; leaves(); }); });
    want("Service door open", "DOOR_OPEN -> BOOT", "RETURN_ITEM -> IDLE"); never("EVENT", "FAULT"); }},
  {"door cuts only the 12 V", [] { arrives(5); oneItem(); on("Decision", [] { in(.4, [] { motorPower(false); }); });
    want("FAULT: Cradle stuck"); never("EVENT", "Service door open"); }},
  {"door, both switches", [] { arrives(5); oneItem();
    on("Decision", [] { in(.4, [] { motorPower(false); }); in(.41, [] { doorOpen = true; }); in(5, [] { doorOpen = false; });
      in(5.01, [] { motorPower(true); }); in(12, [] { itemCm = 35; leaves(); }); });
    want("Service door open", "DOOR_OPEN -> BOOT", "RETURN_ITEM -> IDLE"); never("EVENT", "FAULT"); }},
  {"item stuck", [] { arrives(5); on("OPEN -> WAIT", insertItem); want("FAULT: Item stuck"); never("EVENT", "CODE"); }},
  {"starts at left end", [] { arrives(5); attr["startLeft"] = 75; want("BOOT -> IDLE"); never("FAULT"); }},
  {"starts to the right", [] { arrives(5); attr["startLeft"] = -40; want("BOOT -> IDLE"); never("FAULT"); }},
  // ----- Points sessions -----
  {"session, two items", [] { secretKey(); endAt = 110e6; arrives(5); oneItem();
    on("plastic=1 metal=0", [] { attr["sees"] = 2; metal = true; look(1, "P1 M0 code:", "24455 41802"); oneItem();
      on("OPEN -> WAIT", [] { look(.5, "Put ONE item in", "24455 41802"); }); });
    on("plastic=1 metal=1", [] { leaves(); look(8, "P1 M1 code:", "45917 57951"); look(25, "P1 M1 code:", "45917 57951");
      look(60, "EcoPulse ready", "Come closer"); });
    want("counter=1 plastic=1 metal=1", "Session 1 ended: nobody in front", "SCREEN OK EcoPulse"); never("FAULT", "TEST", "Session 2"); }},
  {"session ends after 60 s", [] { secretKey(); endAt = 110e6; arrives(5); oneItem();
    want("Session 1 ended: no more items"); never("nobody in front", "FAULT"); }},
  {"next person, new session", [] { secretKey(); endAt = 110e6; arrives(5); oneItem(); on("plastic=1", leaves);
    on("Session 1 ended", [] { arrives(5); oneItem(); on("-> OPEN", [] { look(.5, "Welcome", "Opening"); }); });
    want("SCREEN OK Welcome", "CODE 34192 71406 machine=1 counter=2 plastic=1 metal=0"); never("FAULT"); }},
  // The port opens again after an item. The first person goes, and the next comes 14.5 s later.
  {"next person at an open port", [] { secretKey(); endAt = 110e6; arrives(5); oneItem();
    on("CODE", [] { on("OPEN -> WAIT", [] { in(1, [] { leaves(); arrives(14.5); oneItem(); in(15.5, insertItem); }); }); });
    want("Session 1 ended: nobody in front", "User left: closing", "counter=2 plastic=1"); never("counter=1 plastic=2", "FAULT"); }},
  {"person stays at an open port", [] { secretKey(); arrives(5); oneItem();
    on("CODE", [] { on("OPEN -> WAIT", [] { in(13, insertItem); on("Tipped", [] { in(.2, [] { itemCm = 35; }); }); }); });
    want("counter=1 plastic=2"); never("Session 1 ended", "FAULT"); }},
  {"session full", [] { secretKey(); nvs["session"] = 254; endAt = 420e6; arrives(5); manyItems();
    on("ended: full", [] { in(1, leaves); arrives(2); look(5, "P20 M0 code:", "07646 87821"); look(28, "P20 M0 code:", "07646 87821"); });
    want("counter=255 plastic=20 metal=0", "Session 255 ended: full", "counter=256 plastic=1"); never("plastic=21", "FAULT"); }},
  {"power cut before the code", [] { secretKey(); nvs["session"] = 41; arrives(5); oneItem(); on("Session 42 started", powerCut); }},
  {"power cut after the code", [] { secretKey(); nvs["session"] = 41; arrives(5); oneItem(); on("counter=42", [] { in(.5, powerCut); }); }},
  {"after_power_cut", [] {         // second half of the two above
    secretKey(); logText = getenv("SIM_LOG");
    char k[20]; long v; int n;
    for (const char *m = getenv("SIM_NVS"); sscanf(m, "%19s %ld %n", k, &v, &n) == 2; m += n) nvs[k] = v;
    arrives(5); oneItem(); on("Session 43", [] { on("CODE", [] { leaves(); }); });
    bool shown = logText.find("counter=42") != std::string::npos;
    want("Session 42 started", "Session 43 started", "counter=43 plastic=1");
    never("Session 44", "counter=42 plastic=2"); if (!shown) never("counter=42"); }},
  {"counter cannot be saved", [] { secretKey(); nvsBroken = true; arrives(5); oneItem();
    on("CODE", [] { leaves(); look(1, "Item accepted", "No code"); }); want("NOT saved", "CODE none"); never("FAULT"); }},
  {"door opens, code stays", [] { secretKey(); endAt = 110e6; arrives(5); oneItem();
    on("CODE", [] { in(3, [] { doorOpen = true; }); look(6, "P1 M0 code:", "24455 41802"); look(60, "Door open", "Motors stopped"); });
    want("Session 1 ended", "SCREEN OK Door open"); never("FAULT"); }},
  // ----- Serial commands -----
  {"k uses the test key", [] { secretKey(); nvsKey = "a different key, 32 bytes long.."; type(6, "k 1 42 3 2\nsk 1 70000000000\nz");
    want("TEST CODE 83467 95127", "POINTS machine=1 last", "Use: k", "Counters cleared"); }},
  {"k without a line ending", [] { type(6, "k 1 42 3 2"); type(12, "k"); type(18, "s");
    want("TEST CODE 83467 95127", "Use: k", "STATUS"); }},
};
#endif
