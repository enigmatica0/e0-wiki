import java.lang.reflect.Method;
import java.lang.reflect.Modifier;

/** Starts the 1.2.5 client connected to a server: E0ClientLaunch USER HOST:PORT. Calls Minecraft.startMainThread(user,
 *  session, "host:port") by reflection (its name is obfuscated: the static method taking three Strings). */
public class E0ClientLaunch {
   public static void main(String[] a) throws Exception {
      Class c = Class.forName("net.minecraft.client.Minecraft");
      for (Method m : c.getDeclaredMethods()) {
         Class[] p = m.getParameterTypes();
         if (Modifier.isStatic(m.getModifiers()) && p.length == 3 && p[0] == String.class && p[1] == String.class && p[2] == String.class) {
            m.setAccessible(true);
            m.invoke(null, a[0], "-", a[1]);
            return;
         }
      }

      throw new IllegalStateException("startMainThread not found");
   }
}
