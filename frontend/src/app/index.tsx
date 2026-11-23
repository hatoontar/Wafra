import { Link, useRouter } from 'expo-router';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';

export default function HomeScreen() {
  const router = useRouter();
  return (
    <View style={styles.container}>
      <View style={styles.content}>

        <Image
          source={require('../../assets/images/logo.jpg')}
          style={styles.logo}
          resizeMode="contain"
        />

        <Text style={styles.welcome}>مرحباً بك</Text>

        <Pressable 
          style={styles.createButton}
          onPress={() => router.push('/register')}
        >
          <Text style={styles.createButtonText}>إنشاء حساب</Text>
        </Pressable>

        <Pressable
            style={styles.loginButton}
              onPress={() => router.push('/login')}
        >
          <Text style={styles.loginButtonText}>تسجيل الدخول</Text>
        </Pressable>

        <Pressable onPress={() => router.push('/forgot-password')}>
          <Text style={styles.forgotPassword}>
             إعادة تعيين كلمة المرور
          </Text>
        </Pressable>

        {/* Temporary links just for testing these screens while there is no login yet.
            `replace` clears this welcome screen from history, so swiping back
            from inside buyer/admin can't land here. */}
        <Link replace href="/buyer" style={styles.devLink}>
          معاينة شاشات المشتري (Buyer) ←
        </Link>
        <Link replace href="/admin" style={styles.devLink}>
          معاينة شاشات الأدمن (Admin) ←
        </Link>

      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#FAFFFC',
  },

  content: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 32,
  },

  logo: {
    width: 240,
    height: 300,
    marginBottom: 10,
  },

  welcome: {
    fontSize: 28,
    color: '#009B63',
    marginBottom: 55,
    textAlign: 'center',
  },

  createButton: {
    width: '100%',
    maxWidth: 390,
    height: 64,
    backgroundColor: '#00B85A',
    borderRadius: 17,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 18,
  },

  createButtonText: {
    color: '#FFFFFF',
    fontSize: 19,
  },

  loginButton: {
    width: '100%',
    maxWidth: 390,
    height: 64,
    borderWidth: 2,
    borderColor: '#00B85A',
    borderRadius: 17,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 20,
  },

  loginButtonText: {
    color: '#00A65A',
    fontSize: 19,
  },

  forgotPassword: {
    color: '#405064',
    fontSize: 15,
    textDecorationLine: 'underline',
  },

  devLink: {
    marginTop: 24,
    color: '#8A8F98',
    fontSize: 13,
    textDecorationLine: 'underline',
  },
});