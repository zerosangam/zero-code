#include <stdio.h>
#include<ctype.h>

int main()
{
   char ch;
    printf("Enter a character: ");
    scanf("%c", &ch);
     if (isupper((unsigned char)ch))
    {
       printf("This is a uppercase later \n");
    }
    else printf(" This is a lowecase later \n");
     

    return 0;
}