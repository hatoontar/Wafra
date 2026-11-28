import { useRouter } from 'expo-router';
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
    paddingBottom: 60, // lifts everything a little above the middle
  },

  logo: {
    width: 240,
    height: 300,
    marginBottom: 10,
  },

  welcome: {
    fontSize: 28,
    color: '#0A6641', // deep green, like the logo's lettering
    marginTop: -18, // closer to the logo
    marginBottom: 73, // keeps the buttons where they were
    textAlign: 'center',
  },

  createButton: {
    width: '100%',
    maxWidth: 390,
    height: 58,
    backgroundColor: '#00B85A',
    borderRadius: 15,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 18,
  },

  createButtonText: {
    color: '#FFFFFF',
    fontSize: 18,
  },

  loginButton: {
    width: '100%',
    maxWidth: 390,
    height: 58,
    borderWidth: 2,
    borderColor: '#00B85A',
    borderRadius: 15,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 20,
  },

  loginButtonText: {
    color: '#00A65A',
    fontSize: 18,
  },

  forgotPassword: {
    color: '#405064',
    fontSize: 15,
    textDecorationLine: 'underline',
  },
});