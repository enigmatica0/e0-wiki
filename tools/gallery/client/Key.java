import java.awt.Robot;
import java.awt.event.InputEvent;

/** Key ARG...: input on $DISPLAY, slowly enough for LWJGL to see it. An ARG is an AWT key code to press and release
 *  (112 F1, 27 Escape, 69 E), "move:X,Y" to move the pointer, "click:X,Y" to press and release the left button
 *  there, or "wait:MS". */
public class Key {
   public static void main(String[] a) throws Exception {
      Robot r = new Robot();
      for (String k : a) {
         if (k.startsWith("move:")) {
            String[] xy = k.substring(5).split(",");
            r.mouseMove(Integer.parseInt(xy[0]), Integer.parseInt(xy[1]));
            Thread.sleep(300);
         } else if (k.startsWith("click:")) {
            String[] xy = k.substring(6).split(",");
            r.mouseMove(Integer.parseInt(xy[0]), Integer.parseInt(xy[1]));
            Thread.sleep(300);
            r.mousePress(InputEvent.BUTTON1_DOWN_MASK);
            Thread.sleep(500);
            r.mouseRelease(InputEvent.BUTTON1_DOWN_MASK);
            Thread.sleep(500);
         } else if (k.startsWith("wait:")) {
            Thread.sleep(Long.parseLong(k.substring(5)));
         } else {
            int c = Integer.parseInt(k);
            r.keyPress(c);
            Thread.sleep(200);
            r.keyRelease(c);
            Thread.sleep(500);
         }
      }
   }
}
