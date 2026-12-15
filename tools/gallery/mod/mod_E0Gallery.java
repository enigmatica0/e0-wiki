package net.minecraft.src;

import forge.DimensionManager;
import forge.IChatHandler;
import forge.MinecraftForge;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Iterator;
import java.util.List;
import java.util.Random;
import net.minecraft.server.MinecraftServer;

/** Gallery test mod (e0-wiki tools/gallery): builds gallery scenes on a throwaway server and holds a camera player.
 *  Only for the server gallery.py starts; never ship it. Written with MCP names, reobfuscated by gallery.py.
 *
 *  Console commands "gal ID CMD ARGS..." (ID is a token the driver picks); each appends "ID ok [info]" or
 *  "ID err MESSAGE" to gallery.txt in the server directory. Coordinates are absolute block coordinates.
 *    load DIM X0 Z0 X1 Z1              load (generate and populate) the chunks covering the area, 2 chunks of margin
 *    fill DIM X0 Y0 Z0 X1 Y1 Z1 BLOCK  set every block of the box (BLOCK see below; "0" is air), no block updates
 *    set DIM X Y Z BLOCK [notify]      one block; "notify" runs block updates as a placed block would
 *    gen DIM X Y Z CLASS SEED [ARG...] run a world generator: CLASS (a mod class name)
 *                                      constructed with the int ARGs; a WorldGenerator's generate(world, rand, x,
 *                                      y, z), else the class's (static or instance) method with the parameters
 *                                      (World, Random, int, int, int), named by an ARG "method=NAME" if several;
 *                                      ARGs no constructor takes go to a static method's further int/boolean
 *                                      parameters: (World, Random, int, int, int, ARG...)
 *    biome DIM X0 Z0 X1 Z1 BIOME       set the stored biome id of the columns (for chunks not yet sent)
 *    light DIM X0 Y0 Z0 X1 Y1 Z1       recompute sky and block light in the box
 *    hold PLAYER DIM X Y Z YAW PITCH TIME X0 Y0 Z0 X1 Y1 Z1
 *                                      move PLAYER into DIM if needed and keep it at X Y Z (feet) facing YAW PITCH
 *                                      every tick; keep the time of day at TIME (-1: leave it), clear weather, and
 *                                      remove other entities in the box (mobs wandering into the picture)
 *    release                           stop holding
 *  BLOCK: "ID" or "ID:META", ID a number or a static field of a mod class holding a Block or an int, e.g.
 *  "AetherBlocks.Grass:1" or "mod_Aether.idBlockAetherPlant:2" (mod classes by their simple name). */
public class mod_E0Gallery extends BaseMod implements IChatHandler {
   static String holdPlayer;
   static int holdDim;
   static double[] hold;
   static long holdTime = -1;
   static AxisAlignedBB holdBox;
   static int holdTicks;

   @Override
   public String getVersion() {
      return "gallery";
   }

   @Override
   public void load() {
      MinecraftForge.registerChatHandler(this);
      ModLoader.setInGameHook(this, true, false);
   }

   @Override
   public boolean onTickInGame(MinecraftServer mc) {
      if (hold == null) {
         return true;
      }

      EntityPlayerMP p = mc.configManager.getPlayerEntity(holdPlayer);
      World w = DimensionManager.getWorld(holdDim);
      if (p == null || w == null) {
         return true;
      }

      if (holdTime >= 0) {
         w.setWorldTime(holdTime);
         World o = DimensionManager.getWorld(0);
         if (o != null && o != w) {
            o.setWorldTime(holdTime);
         }
      }

      w.getWorldInfo().setRaining(false);
      w.getWorldInfo().setThundering(false);
      if (p.dimension == holdDim) {
         if (!p.capabilities.isFlying || ++holdTicks % 20 == 0) {   // flying: no gravity between the teleports
            p.capabilities.allowFlying = true;
            p.capabilities.isFlying = true;
            p.playerNetServerHandler.sendPacket(new Packet202PlayerAbilities(p.capabilities));
         }

         p.playerNetServerHandler.teleportTo(hold[0], hold[1], hold[2], (float)hold[3], (float)hold[4]);
         p.fallDistance = 0.0F;
         List l = w.getEntitiesWithinAABB(Entity.class, holdBox);
         for (Object e : l) {
            if (!(e instanceof EntityPlayer)) {
               ((Entity)e).setDead();
            }
         }
      }

      return true;
   }

   @Override
   public boolean onServerCommand(Object l, String n, String cmd) {
      if (!cmd.startsWith("gal ")) {
         return false;
      }

      String[] a = cmd.trim().split(" +");
      String id = a.length > 1 ? a[1] : "?";
      String res;
      try {
         String info = this.run(a);
         res = id + " ok" + (info == null ? "" : " " + info);
      } catch (Throwable e) {
         res = id + " err " + e;
         e.printStackTrace();
      }

      try {
         PrintWriter w = new PrintWriter(new FileWriter("gallery.txt", true));
         w.println(res);
         w.close();
      } catch (Exception e) {
         e.printStackTrace();
      }

      return true;
   }

   static int I(String s) {
      return Integer.parseInt(s);
   }

   static World world(String dim) {
      World w = DimensionManager.getWorld(I(dim));
      if (w == null) {
         throw new IllegalArgumentException("no world for dimension " + dim);
      }

      return w;
   }

   /** A mod class by name: as given (the obfuscated server keeps mod classes in the default package), else in
    *  net.minecraft.src (deobfuscated test environments). */
   static Class cls(String name) throws ClassNotFoundException {
      try {
         return Class.forName(name);
      } catch (ClassNotFoundException e) {
         return Class.forName("net.minecraft.src." + name);
      }
   }

   /** BLOCK -> {id, meta} */
   static int[] block(String s) throws Exception {
      String id = s, meta = "0";
      int c = s.lastIndexOf(':');
      if (c >= 0) {
         id = s.substring(0, c);
         meta = s.substring(c + 1);
      }

      int n;
      if (id.matches("[0-9]+")) {
         n = I(id);
      } else {
         int d = id.lastIndexOf('.');
         String cls = id.substring(0, d);
         Field f = cls(cls).getField(id.substring(d + 1));
         Object v = f.get(null);
         n = v instanceof Block ? ((Block)v).blockID : ((Number)v).intValue();
      }

      return new int[] {n, I(meta)};
   }

   private String run(String[] a) throws Exception {
      String c = a[2];
      if (c.equals("load")) {
         World w = world(a[3]);
         int cx0 = Math.min(I(a[4]), I(a[6])) >> 4, cz0 = Math.min(I(a[5]), I(a[7])) >> 4;
         int cx1 = Math.max(I(a[4]), I(a[6])) >> 4, cz1 = Math.max(I(a[5]), I(a[7])) >> 4;
         int k = 0;
         for (int cx = cx0 - 2; cx <= cx1 + 2; cx++) {
            for (int cz = cz0 - 2; cz <= cz1 + 2; cz++) {
               w.getChunkProvider().loadChunk(cx, cz);
               k++;
            }
         }

         return k + " chunks";
      } else if (c.equals("fill")) {
         World w = world(a[3]);
         int[] b = block(a[10]);
         int x0 = Math.min(I(a[4]), I(a[7])), y0 = Math.min(I(a[5]), I(a[8])), z0 = Math.min(I(a[6]), I(a[9]));
         int x1 = Math.max(I(a[4]), I(a[7])), y1 = Math.max(I(a[5]), I(a[8])), z1 = Math.max(I(a[6]), I(a[9]));
         for (int x = x0; x <= x1; x++) {
            for (int z = z0; z <= z1; z++) {
               for (int y = y1; y >= y0; y--) {   // top down: clearing opens the sky from above
                  // again if the old block's removal put something there (a picked Berry Bush leaves its stem)
                  for (int k = 0; k < 3 && (k == 0 || w.getBlockId(x, y, z) != b[0]); k++) {
                     w.setBlockAndMetadata(x, y, z, b[0], b[1]);
                  }
               }
            }
         }

         w.markBlocksDirty(x0, y0, z0, x1, y1, z1);
         return null;
      } else if (c.equals("set")) {
         World w = world(a[3]);
         int[] b = block(a[7]);
         int x = I(a[4]), y = I(a[5]), z = I(a[6]);
         if (a.length > 8 && a[8].equals("notify")) {
            w.setBlockAndMetadataWithNotify(x, y, z, b[0], b[1]);
         } else {
            w.setBlockAndMetadata(x, y, z, b[0], b[1]);
            w.markBlockNeedsUpdate(x, y, z);
         }

         return w.getBlockId(x, y, z) + ":" + w.getBlockMetadata(x, y, z);
      } else if (c.equals("gen")) {
         World w = world(a[3]);
         int x = I(a[4]), y = I(a[5]), z = I(a[6]);
         String cn = a[7];
         Random r = new Random(Long.parseLong(a[8]));
         java.util.List<Integer> args = new java.util.ArrayList<Integer>();
         String method = null;
         for (int i = 9; i < a.length; i++) {
            if (a[i].startsWith("method=")) {
               method = a[i].substring(7);
            } else {
               args.add(I(a[i]));
            }
         }

         Class cls = cls(cn);
         Object o = null;
         for (Constructor k : cls.getDeclaredConstructors()) {
            Class[] p = k.getParameterTypes();
            if (p.length != args.size()) {
               continue;
            }

            Object[] v = new Object[p.length];
            boolean fits = true;
            for (int i = 0; i < p.length && fits; i++) {
               if (p[i] == int.class) {
                  v[i] = args.get(i);
               } else if (p[i] == boolean.class) {
                  v[i] = args.get(i) != 0;
               } else {
                  fits = false;
               }
            }

            if (fits) {
               k.setAccessible(true);
               o = k.newInstance(v);
               break;
            }
         }

         Object ok;
         if (o instanceof WorldGenerator && method == null) {
            ok = ((WorldGenerator)o).generate(w, r, x, y, z);
         } else {
            // ARGs no constructor took go to a static method's parameters after (World, Random, int, int, int)
            int extra = o == null ? args.size() : 0;
            Method m = null;
            for (Class k = cls; k != null && m == null; k = k.getSuperclass()) {
               for (Method mm : k.getDeclaredMethods()) {
                  Class[] p = mm.getParameterTypes();
                  boolean fits = p.length == 5 + extra && p[0].isAssignableFrom(World.class) && p[1] == Random.class && p[2] == int.class
                     && p[3] == int.class && p[4] == int.class && (method == null || mm.getName().equals(method))
                     && (extra == 0 || Modifier.isStatic(mm.getModifiers()));
                  for (int i = 5; i < p.length && fits; i++) {
                     fits = p[i] == int.class || p[i] == boolean.class;
                  }

                  if (fits) {
                     m = mm;
                     break;
                  }
               }
            }

            if (m == null) {
               throw new NoSuchMethodException(cn + ": no method (World, Random, int, int, int)" + (method == null ? "" : " named " + method));
            }

            if (o == null && !Modifier.isStatic(m.getModifiers())) {
               throw new NoSuchMethodException(cn + ": no constructor for " + args);
            }

            Class[] p = m.getParameterTypes();
            Object[] v = new Object[p.length];
            v[0] = w;
            v[1] = r;
            v[2] = x;
            v[3] = y;
            v[4] = z;
            for (int i = 5; i < p.length; i++) {
               v[i] = p[i] == int.class ? (Object)args.get(i - 5) : (Object)(args.get(i - 5) != 0);
            }

            m.setAccessible(true);
            ok = m.invoke(Modifier.isStatic(m.getModifiers()) ? null : o, v);
         }

         return "generated " + ok;
      } else if (c.equals("biome")) {
         World w = world(a[3]);
         int x0 = Math.min(I(a[4]), I(a[6])), z0 = Math.min(I(a[5]), I(a[7])), x1 = Math.max(I(a[4]), I(a[6])), z1 = Math.max(I(a[5]), I(a[7]));
         byte b = (byte)I(a[8]);
         for (int x = x0; x <= x1; x++) {
            for (int z = z0; z <= z1; z++) {
               Chunk ch = w.getChunkFromChunkCoords(x >> 4, z >> 4);
               byte[] arr = ch.getBiomeArray();
               arr[(z & 15) << 4 | x & 15] = b;
               ch.setBiomeArray(arr);
               ch.isModified = true;
            }
         }

         return null;
      } else if (c.equals("light")) {
         World w = world(a[3]);
         int x0 = Math.min(I(a[4]), I(a[7])), y0 = Math.min(I(a[5]), I(a[8])), z0 = Math.min(I(a[6]), I(a[9]));
         int x1 = Math.max(I(a[4]), I(a[7])), y1 = Math.max(I(a[5]), I(a[8])), z1 = Math.max(I(a[6]), I(a[9]));
         for (int x = x0; x <= x1; x++) {
            for (int z = z0; z <= z1; z++) {
               for (int y = y1; y >= y0; y--) {
                  w.updateAllLightTypes(x, y, z);
               }
            }
         }

         w.markBlocksDirty(x0, y0, z0, x1, y1, z1);
         return null;
      } else if (c.equals("hold")) {
         MinecraftServer srv = ModLoader.getMinecraftServerInstance();
         final EntityPlayerMP p = srv.configManager.getPlayerEntity(a[3]);
         if (p == null) {
            throw new IllegalArgumentException("no player " + a[3]);
         }

         int dim = I(a[4]);
         world(a[4]);
         final double x = Double.parseDouble(a[5]), y = Double.parseDouble(a[6]), z = Double.parseDouble(a[7]);
         final float yaw = Float.parseFloat(a[8]), pitch = Float.parseFloat(a[9]);
         hold = null;
         holdPlayer = a[3];
         holdDim = dim;
         holdTime = Long.parseLong(a[10]);
         holdBox = AxisAlignedBB.getBoundingBox(I(a[11]), I(a[12]), I(a[13]), I(a[14]) + 1, I(a[15]) + 1, I(a[16]) + 1);
         if (p.dimension != dim) {
            srv.configManager.sendPlayerToOtherDimension(p, dim, new Teleporter() {
               @Override
               public void placeInPortal(World world, Entity e) {
                  e.setLocationAndAngles(x, y, z, yaw, pitch);
                  e.motionX = e.motionY = e.motionZ = 0.0;
               }
            });
         }

         hold = new double[] {x, y, z, yaw, pitch};
         return "dimension " + p.dimension;
      } else if (c.equals("release")) {
         hold = null;
         return null;
      }

      throw new IllegalArgumentException("unknown command " + c);
   }

   @Override
   public boolean onChatCommand(EntityPlayer p, boolean isOp, String cmd) {
      return false;
   }

   @Override
   public String onServerChat(EntityPlayer p, String msg) {
      return msg;
   }

   @Override
   public String onServerCommandSay(Object l, String n, String msg) {
      return msg;
   }

   @Override
   public String onClientChatRecv(String msg) {
      return msg;
   }
}
