#include <stdio.h>

int main()
{
    int a;
    printf("Enter your digit for : \n");
    scanf("%d", &a);
    if (a%2==0)
    {
        printf("The last digit is Even \n");
    }
    else
        printf("The lasat digit is Odd\n");
    
    return 0;
}
