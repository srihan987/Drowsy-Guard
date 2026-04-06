
const int GREEN_LED = 8;
const int RED_LED   = 9;
const int BUZZER    = 10;

bool alertMode = false;
unsigned long lastBeepTime = 0;
bool buzzerState = false;

void setup() {
  Serial.begin(9600);

  pinMode(GREEN_LED, OUTPUT);
  pinMode(RED_LED,   OUTPUT);
  pinMode(BUZZER,    OUTPUT);


  for (int i = 0; i < 3; i++) {
    digitalWrite(GREEN_LED, HIGH);
    digitalWrite(RED_LED,   HIGH);
    delay(150);
    digitalWrite(GREEN_LED, LOW);
    digitalWrite(RED_LED,   LOW);
    delay(150);
  }


  setAwake();

  Serial.println("DrowsyGuard Arduino ready.");
}

void loop() {

  if (Serial.available() > 0) {
    char signal = Serial.read();

    if (signal == '1') {
      alertMode = true;
      setAlert();
    } else if (signal == '0') {
      alertMode = false;
      setAwake();
    }
  }


  if (alertMode) {
    unsigned long now = millis();
    if (now - lastBeepTime >= 500) {
      buzzerState = !buzzerState;
      digitalWrite(BUZZER, buzzerState ? HIGH : LOW);
      lastBeepTime = now;
    }
  }
}


void setAwake() {
  digitalWrite(GREEN_LED, HIGH);  
  digitalWrite(RED_LED,   LOW);   
  digitalWrite(BUZZER,    LOW);   
  buzzerState = false;
}

void setAlert() {
  digitalWrite(GREEN_LED, LOW);   
  digitalWrite(RED_LED,   HIGH);  
  
}
